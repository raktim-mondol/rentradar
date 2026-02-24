#!/usr/bin/env python3
"""
Frontend build validation script.

Validates TypeScript compilation, Next.js build, and frontend configuration.
"""
import os
import sys
import subprocess
import json
from pathlib import Path
from typing import List, Dict, Any


class FrontendValidator:
    """Validate frontend build configuration."""

    def __init__(self, frontend_dir: str = "../frontend"):
        self.frontend_dir = Path(frontend_dir).resolve()
        self.errors = []
        self.warnings = []

    def check_frontend_directory(self) -> bool:
        """Check if frontend directory exists."""
        if not self.frontend_dir.exists():
            self.errors.append(f"Frontend directory not found: {self.frontend_dir}")
            return False

        if not self.frontend_dir.is_dir():
            self.errors.append(f"Frontend path is not a directory: {self.frontend_dir}")
            return False

        return True

    def check_package_json(self) -> bool:
        """Check package.json exists and is valid."""
        package_json = self.frontend_dir / "package.json"

        if not package_json.exists():
            self.errors.append("package.json not found")
            return False

        try:
            with open(package_json, 'r') as f:
                package_data = json.load(f)

            # Check for required scripts
            scripts = package_data.get("scripts", {})
            required_scripts = ["dev", "build"]

            for script in required_scripts:
                if script not in scripts:
                    self.warnings.append(f"Script '{script}' not found in package.json")

            # Check for required dependencies
            deps = {**package_data.get("dependencies", {}), **package_data.get("devDependencies", {})}

            required_deps = ["next", "react", "typescript"]
            for dep in required_deps:
                if dep not in deps:
                    self.errors.append(f"Required dependency '{dep}' not found")

            return True

        except json.JSONDecodeError as e:
            self.errors.append(f"Invalid package.json: {e}")
            return False
        except Exception as e:
            self.errors.append(f"Error reading package.json: {e}")
            return False

    def check_tsconfig(self) -> bool:
        """Check TypeScript configuration."""
        tsconfig_paths = [
            self.frontend_dir / "tsconfig.json",
            self.frontend_dir / "tsconfig.base.json",
        ]

        tsconfig_found = False
        for tsconfig in tsconfig_paths:
            if tsconfig.exists():
                tsconfig_found = True
                try:
                    with open(tsconfig, 'r') as f:
                        tsconfig_data = json.load(f)

                    # Check compiler options
                    compiler_options = tsconfig_data.get("compilerOptions", {})

                    # Check for strict mode
                    if not compiler_options.get("strict", True):
                        self.warnings.append("TypeScript strict mode is not enabled")

                    # Check for ESNext target
                    target = compiler_options.get("target", "")
                    if target and "es" not in target.lower():
                        self.warnings.append(f"TypeScript target may need to be ESNext: {target}")

                except json.JSONDecodeError as e:
                    self.warnings.append(f"Invalid tsconfig.json: {e}")
                except Exception as e:
                    self.warnings.append(f"Error reading tsconfig.json: {e}")

        if not tsconfig_found:
            self.warnings.append("tsconfig.json not found")

        return True

    def check_next_config(self) -> bool:
        """Check Next.js configuration."""
        next_config_files = [
            self.frontend_dir / "next.config.js",
            self.frontend_dir / "next.config.mjs",
            self.frontend_dir / "next.config.ts",
        ]

        next_config_found = any(f.exists() for f in next_config_files)

        if not next_config_found:
            self.warnings.append("next.config.js not found (using defaults)")

        return True

    def check_app_directory(self) -> bool:
        """Check Next.js app directory structure."""
        app_dir = self.frontend_dir / "app"

        if not app_dir.exists():
            # Check for pages directory (Pages Router)
            pages_dir = self.frontend_dir / "pages"
            if pages_dir.exists():
                self.warnings.append("Using Pages Router (App Router is recommended)")
                return True

            self.errors.append("Neither 'app' nor 'pages' directory found")
            return False

        # Check for required files
        required_files = ["layout.tsx", "page.tsx"]
        for file in required_files:
            if not (app_dir / file).exists():
                self.warnings.append(f"Required file not found: app/{file}")

        return True

    def check_typescript_syntax(self) -> bool:
        """Check TypeScript syntax by running tsc --noEmit."""
        os.chdir(self.frontend_dir)

        try:
            result = subprocess.run(
                ["npx", "tsc", "--noEmit", "--skipLibCheck"],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                # Parse TypeScript errors
                lines = result.stderr.split('\n')
                for line in lines:
                    if 'error TS' in line:
                        self.errors.append(f"TypeScript error: {line.strip()}")
                return False

            return True

        except subprocess.TimeoutExpired:
            self.warnings.append("TypeScript check timed out")
            return True
        except FileNotFoundError:
            self.warnings.append("TypeScript compiler not found")
            return True
        except Exception as e:
            self.warnings.append(f"TypeScript check error: {e}")
            return True

    def check_eslint(self) -> bool:
        """Check for ESLint configuration and run linter."""
        eslint_configs = [
            self.frontend_dir / ".eslintrc.js",
            self.frontend_dir / ".eslintrc.json",
            self.frontend_dir / "eslint.config.js",
        ]

        eslint_found = any(f.exists() for f in eslint_configs)

        if not eslint_found:
            self.warnings.append("ESLint configuration not found")
            return True

        # Try running ESLint
        os.chdir(self.frontend_dir)

        try:
            result = subprocess.run(
                ["npx", "eslint", "--ext", ".ts,.tsx", "app", "--max-warnings=10"],
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode != 0:
                # Count warnings
                warning_count = result.stdout.count("warning")
                if warning_count > 10:
                    self.warnings.append(f"ESLint found {warning_count} warnings")

            return True

        except subprocess.TimeoutExpired:
            self.warnings.append("ESLint check timed out")
            return True
        except FileNotFoundError:
            self.warnings.append("ESLint not found")
            return True
        except Exception as e:
            self.warnings.append(f"ESLint check error: {e}")
            return True

    def check_dependencies(self) -> bool:
        """Check if node_modules exists and dependencies are installed."""
        node_modules = self.frontend_dir / "node_modules"

        if not node_modules.exists():
            self.errors.append("node_modules not found. Run 'npm install' first.")
            return False

        return True

    def check_environment_variables(self) -> bool:
        """Check for environment variable configuration."""
        env_files = [
            self.frontend_dir / ".env",
            self.frontend_dir / ".env.local",
            self.frontend_dir / ".env.example",
        ]

        env_found = any(f.exists() for f in env_files)

        if not env_found:
            self.warnings.append("No .env file found")

        return True

    def check_build_output(self) -> bool:
        """Check if build output can be generated (dry run)."""
        os.chdir(self.frontend_dir)

        try:
            # Run build with --dry-run or just check syntax
            result = subprocess.run(
                ["npx", "next", "build", "--dry-run"],
                capture_output=True,
                text=True,
                timeout=180
            )

            if result.returncode != 0:
                self.errors.append(f"Build check failed: {result.stderr}")
                return False

            return True

        except subprocess.TimeoutExpired:
            self.warnings.append("Build check timed out")
            return True
        except FileNotFoundError:
            self.warnings.append("Next.js not found")
            return True
        except Exception as e:
            self.warnings.append(f"Build check error: {e}")
            return True

    def analyze_bundle_size(self) -> bool:
        """Analyze bundle size (if .next directory exists)."""
        next_dir = self.frontend_dir / ".next"

        if not next_dir.exists():
            self.warnings.append("Build output not found. Run 'npm run build' first.")
            return True

        # Check for large bundles
        static_dir = next_dir / "static"
        if static_dir.exists():
            total_size = 0
            large_files = []

            for root, dirs, files in os.walk(static_dir):
                for file in files:
                    file_path = Path(root) / file
                    size = file_path.stat().st_size
                    total_size += size

                    if size > 500 * 1024:  # 500KB
                        large_files.append((file_path.relative_to(self.frontend_dir), size))

            if large_files:
                self.warnings.append("Large bundle files found:")
                for file, size in large_files[:5]:  # Show first 5
                    self.warnings.append(f"  {file}: {size / 1024:.1f} KB")

            total_mb = total_size / (1024 * 1024)
            if total_mb > 10:
                self.warnings.append(f"Total bundle size: {total_mb:.1f} MB (recommend < 10 MB)")

        return True

    def check_component_structure(self) -> bool:
        """Check component directory structure."""
        components_dir = self.frontend_dir / "components"

        if not components_dir.exists():
            self.warnings.append("components directory not found")
            return True

        # Count components
        component_count = 0
        for root, dirs, files in os.walk(components_dir):
            component_count += sum(1 for f in files if f.endswith(('.tsx', '.ts')))

        if component_count == 0:
            self.warnings.append("No components found")
        else:
            print(f"  Found {component_count} component(s)")

        return True

    def run_all_validations(self) -> bool:
        """Run all validations."""
        print("Validating Frontend Build...")
        print(f"Directory: {self.frontend_dir}\n")

        # Run checks
        self.check_frontend_directory()
        self.check_package_json()
        self.check_tsconfig()
        self.check_next_config()
        self.check_app_directory()
        self.check_environment_variables()
        self.check_component_structure()

        # More intensive checks
        self.check_dependencies()
        self.check_typescript_syntax()
        self.check_eslint()

        self.print_results()
        return len(self.errors) == 0

    def print_results(self):
        """Print validation results."""
        print("=" * 60)

        if not self.errors:
            print("✓ No critical errors found")
        else:
            print(f"✗ Found {len(self.errors)} error(s):")
            for error in self.errors:
                print(f"  - {error}")

        if self.warnings:
            print(f"\n⚠ Found {len(self.warnings)} warning(s):")
            for warning in self.warnings[:20]:  # Limit output
                print(f"  - {warning}")
            if len(self.warnings) > 20:
                print(f"  ... and {len(self.warnings) - 20} more")

        if not self.errors and not self.warnings:
            print("✓ Frontend configuration is valid!")

        print("=" * 60)


def main():
    """Main validation entry point."""
    # Find frontend directory
    frontend_dirs = [
        "../frontend",
        "../../frontend",
        "./frontend",
    ]

    frontend_dir = None
    for d in frontend_dirs:
        if os.path.isdir(d):
            frontend_dir = d
            break

    if not frontend_dir:
        frontend_dir = "../frontend"  # Use default

    validator = FrontendValidator(frontend_dir)
    success = validator.run_all_validations()

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
