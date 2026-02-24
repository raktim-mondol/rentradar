#!/usr/bin/env python3
"""
Docker Compose configuration validation script.

Validates Docker compose files for syntax, configuration, and best practices.
"""
import os
import sys
import yaml
import subprocess
from pathlib import Path
from typing import Dict, List, Any


class DockerValidator:
    """Validate Docker Compose configuration."""

    def __init__(self, compose_file: str = "docker-compose.yml"):
        self.compose_file = compose_file
        self.errors = []
        self.warnings = []
        self.config = None

    def load_config(self) -> bool:
        """Load and parse Docker Compose file."""
        try:
            with open(self.compose_file, 'r') as f:
                self.config = yaml.safe_load(f)
            return True
        except FileNotFoundError:
            self.errors.append(f"Docker compose file not found: {self.compose_file}")
            return False
        except yaml.YAMLError as e:
            self.errors.append(f"YAML parsing error: {e}")
            return False

    def validate_syntax(self) -> bool:
        """Validate Docker Compose syntax."""
        if not self.config:
            return False

        if "version" not in self.config and "services" not in self.config:
            self.errors.append("Invalid Docker Compose format: missing 'services' section")
            return False

        return True

    def validate_services(self) -> bool:
        """Validate service configuration."""
        if not self.config or "services" not in self.config:
            return False

        services = self.config["services"]
        valid = True

        # Check for required services
        expected_services = ["postgres", "backend"]
        for service in expected_services:
            if service not in services:
                self.warnings.append(f"Expected service '{service}' not found")

        # Validate each service
        for service_name, service_config in services.items():
            if not isinstance(service_config, dict):
                self.errors.append(f"Service '{service_name}' has invalid configuration")
                valid = False
                continue

            # Check for image or build
            if "image" not in service_config and "build" not in service_config:
                self.warnings.append(f"Service '{service_name}' has no image or build configuration")

            # Validate port configuration
            if "ports" in service_config:
                for port in service_config["ports"]:
                    if isinstance(port, str) and ":" in port:
                        host_port, container_port = port.split(":")[:2]
                        try:
                            int(host_port)
                            int(container_port)
                        except ValueError:
                            self.errors.append(f"Invalid port configuration in '{service_name}'")
                            valid = False

            # Validate environment variables
            if "environment" in service_config:
                env = service_config["environment"]
                if isinstance(env, list):
                    for var in env:
                        if not isinstance(var, str) or "=" not in var:
                            self.errors.append(f"Invalid environment variable format in '{service_name}'")
                            valid = False

        return valid

    def validate_networks(self) -> bool:
        """Validate network configuration."""
        if not self.config:
            return False

        if "networks" in self.config:
            for network_name, network_config in self.config["networks"].items():
                if network_config and not isinstance(network_config, dict):
                    self.warnings.append(f"Invalid network configuration: '{network_name}'")

        return True

    def validate_volumes(self) -> bool:
        """Validate volume configuration."""
        if not self.config:
            return False

        if "volumes" in self.config:
            for volume_name, volume_config in self.config["volumes"].items():
                if volume_config and not isinstance(volume_config, dict):
                    self.warnings.append(f"Invalid volume configuration: '{volume_name}'")

        return True

    def validate_health_checks(self) -> bool:
        """Validate health check configurations."""
        if not self.config or "services" not in self.config:
            return False

        valid = True
        critical_services = ["postgres", "backend", "frontend"]

        for service_name in critical_services:
            if service_name in self.config["services"]:
                service = self.config["services"][service_name]
                if "healthcheck" not in service:
                    self.warnings.append(f"Service '{service_name}' has no health check configured")

        return valid

    def validate_dependencies(self) -> bool:
        """Validate service dependencies."""
        if not self.config or "services" not in self.config:
            return False

        valid = True

        for service_name, service_config in self.config["services"].items():
            if "depends_on" in service_config:
                deps = service_config["depends_on"]
                if isinstance(deps, list):
                    for dep in deps:
                        if dep not in self.config["services"]:
                            self.errors.append(
                                f"Service '{service_name}' depends on non-existent service '{dep}'"
                            )
                            valid = False

        return valid

    def validate_environment_files(self) -> bool:
        """Validate environment file references."""
        if not self.config or "services" not in self.config:
            return False

        valid = True

        for service_name, service_config in self.config["services"].items():
            if "env_file" in service_config:
                env_files = service_config["env_file"]
                if isinstance(env_files, str):
                    env_files = [env_files]

                for env_file in env_files:
                    if not os.path.exists(env_file):
                        self.warnings.append(f"Environment file not found: {env_file}")

        return valid

    def validate_build_contexts(self) -> bool:
        """Validate build contexts."""
        if not self.config or "services" not in self.config:
            return False

        valid = True

        for service_name, service_config in self.config["services"].items():
            if "build" in service_config:
                build_config = service_config["build"]
                if isinstance(build_config, str):
                    build_path = build_config
                elif isinstance(build_config, dict):
                    build_path = build_config.get("context", ".")

                if not os.path.isabs(build_path):
                    build_path = os.path.join(os.path.dirname(self.compose_file), build_path)

                if not os.path.exists(build_path):
                    self.errors.append(f"Build context not found for '{service_name}': {build_path}")
                    valid = False

                # Check for Dockerfile
                dockerfile_path = os.path.join(build_path, "Dockerfile")
                if not os.path.exists(dockerfile_path):
                    self.warnings.append(f"Dockerfile not found for '{service_name}'")

        return valid

    def check_docker_compose_syntax(self) -> bool:
        """Check syntax using docker-compose config command."""
        try:
            result = subprocess.run(
                ["docker-compose", "-f", self.compose_file, "config"],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                self.errors.append(f"Docker Compose syntax error: {result.stderr}")
                return False

            return True
        except FileNotFoundError:
            self.warnings.append("docker-compose command not found")
            return True  # Don't fail if docker-compose isn't installed
        except subprocess.TimeoutExpired:
            self.errors.append("Docker Compose validation timed out")
            return False
        except Exception as e:
            self.warnings.append(f"Docker Compose validation error: {e}")
            return True

    def validate_best_practices(self) -> bool:
        """Validate Docker Compose best practices."""
        if not self.config or "services" not in self.config:
            return False

        valid = True

        for service_name, service_config in self.config["services"].items():
            # Check for restart policy
            if "restart" not in service_config:
                self.warnings.append(f"Service '{service_name}' has no restart policy")

            # Check for resource limits
            if "deploy" not in service_config or "resources" not in service_config.get("deploy", {}):
                self.warnings.append(f"Service '{service_name}' has no resource limits")

            # Check for logging configuration
            if "logging" not in service_config:
                self.warnings.append(f"Service '{service_name}' has no logging configuration")

        return valid

    def run_all_validations(self) -> bool:
        """Run all validations."""
        print("Validating Docker Compose configuration...")
        print(f"File: {self.compose_file}\n")

        # Load config
        if not self.load_config():
            self.print_results()
            return False

        # Run validations
        self.validate_syntax()
        self.validate_services()
        self.validate_networks()
        self.validate_volumes()
        self.validate_health_checks()
        self.validate_dependencies()
        self.validate_environment_files()
        self.validate_build_contexts()
        self.validate_best_practices()

        # Try docker-compose config if available
        self.check_docker_compose_syntax()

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
            for warning in self.warnings:
                print(f"  - {warning}")

        if not self.errors and not self.warnings:
            print("✓ Docker Compose configuration is valid!")

        print("=" * 60)


def main():
    """Main validation entry point."""
    # Find docker-compose.yml
    compose_files = [
        "docker-compose.yml",
        "docker-compose.yaml",
        "../docker-compose.yml",
        "../../docker-compose.yml",
    ]

    compose_file = None
    for f in compose_files:
        if os.path.exists(f):
            compose_file = f
            break

    if not compose_file:
        print("Error: docker-compose.yml file not found")
        return 1

    validator = DockerValidator(compose_file)
    success = validator.run_all_validations()

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
