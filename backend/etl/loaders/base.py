"""
Base Loader Class.

Abstract base class for database loaders providing common functionality
for batch insertion, upsert logic, and error handling.
"""
import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, TypeVar

from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from etl.config import etl_config
from etl.monitoring import ETLLogger

T = TypeVar("T")
logger = logging.getLogger(__name__)


@dataclass
class LoadResult:
    """Result of a load operation."""

    table_name: str
    success: bool
    inserted_count: int = 0
    updated_count: int = 0
    deleted_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    batch_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def total_affected(self) -> int:
        """Total records affected (inserted + updated + deleted)."""
        return self.inserted_count + self.updated_count + self.deleted_count

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "table_name": self.table_name,
            "success": self.success,
            "inserted_count": self.inserted_count,
            "updated_count": self.updated_count,
            "deleted_count": self.deleted_count,
            "skipped_count": self.skipped_count,
            "error_count": self.error_count,
            "total_affected": self.total_affected,
            "batch_count": self.batch_count,
            "duration_seconds": self.duration_seconds,
        }


class BaseLoader(ABC):
    """
    Abstract base class for database loaders.

    Loaders are responsible for:
    - Efficient batch insertion of records
    - Upsert logic (insert or update on conflict)
    - Error handling and retry logic
    - Transaction management
    - Data validation before load
    """

    def __init__(
        self,
        batch_size: int = 1000,
        upsert: bool = True,
        validate_before_load: bool = True,
        dry_run: bool = False,
    ):
        """
        Initialize loader.

        Args:
            batch_size: Number of records per batch
            upsert: Whether to use upsert logic (update on conflict)
            validate_before_load: Whether to validate data before loading
            dry_run: If True, don't actually commit changes
        """
        self.batch_size = batch_size or etl_config.loader.batch_size
        self.upsert = upsert
        self.validate_before_load = validate_before_load
        self.dry_run = dry_run or etl_config.loader.dry_run
        self.logger = ETLLogger(f"loader.{self.__class__.__name__}")

    @abstractmethod
    def get_table_name(self) -> str:
        """Get the target table name."""
        pass

    @abstractmethod
    def get_conflict_columns(self) -> List[str]:
        """Get columns to check for conflicts (for upsert)."""
        pass

    @abstractmethod
    async def validate_record(self, record: Dict[str, Any]) -> bool:
        """
        Validate a single record before loading.

        Args:
            record: Record to validate

        Returns:
            True if valid, False otherwise
        """
        pass

    @abstractmethod
    def prepare_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare a record for database insertion.

        Args:
            record: Raw record data

        Returns:
            Prepared record dict
        """
        pass

    async def load_batch(
        self,
        records: List[Dict[str, Any]],
    ) -> LoadResult:
        """
        Load a batch of records into the database.

        Args:
            records: List of records to load

        Returns:
            LoadResult with statistics
        """
        start_time = datetime.now()
        result = LoadResult(
            table_name=self.get_table_name(),
            success=True,
        )

        if not records:
            result.duration_seconds = (datetime.now() - start_time).total_seconds()
            return result

        async with AsyncSessionLocal() as session:
            try:
                # Validate records if enabled
                if self.validate_before_load:
                    valid_records = []
                    for record in records:
                        if await self.validate_record(record):
                            valid_records.append(record)
                        else:
                            result.skipped_count += 1
                    records = valid_records

                # Prepare records
                prepared_records = [
                    self.prepare_record(record) for record in records
                ]

                # Split into batches
                batches = [
                    prepared_records[i : i + self.batch_size]
                    for i in range(0, len(prepared_records), self.batch_size)
                ]

                # Load each batch
                for batch in batches:
                    if not self.dry_run:
                        batch_result = await self._insert_batch(session, batch)
                        result.inserted_count += batch_result.get("inserted", 0)
                        result.updated_count += batch_result.get("updated", 0)
                        result.skipped_count += batch_result.get("skipped", 0)
                    else:
                        self.logger.info(
                            f"DRY RUN: Would load {len(batch)} records "
                            f"to {self.get_table_name()}"
                        )
                        result.inserted_count += len(batch)

                    result.batch_count += 1

                # Commit if not dry run
                if not self.dry_run:
                    await session.commit()

                result.duration_seconds = (datetime.now() - start_time).total_seconds()

                self.logger.info(
                    f"Loaded {result.total_affected} records to {self.get_table_name()} "
                    f"in {result.duration_seconds:.2f}s"
                )

            except Exception as e:
                await session.rollback()
                result.success = False
                result.error_count = len(records)
                result.errors.append(str(e))
                result.duration_seconds = (datetime.now() - start_time).total_seconds()

                self.logger.error(
                    f"Failed to load batch to {self.get_table_name()}: {e}",
                    exc_info=True,
                )

        return result

    async def _insert_batch(
        self,
        session: AsyncSession,
        records: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """
        Insert a batch of records using upsert logic.

        Args:
            session: Database session
            records: Records to insert

        Returns:
            Dictionary with inserted/updated/skipped counts
        """
        if not records:
            return {"inserted": 0, "updated": 0, "skipped": 0}

        table_name = self.get_table_name()
        conflict_columns = self.get_conflict_columns()

        # Build the insert statement
        stmt = insert(text(table_name))

        # Use PostgreSQL upsert if available
        if self.upsert and conflict_columns:
            # Build the ON CONFLICT clause
            update_columns = [
                col for col in records[0].keys() if col not in conflict_columns
            ]

            if update_columns:
                # Build update statement: col = EXCLUDED.col
                update_dict = {
                    col: getattr(text("EXCLUDED"), col) for col in update_columns
                }

                stmt = stmt.on_conflict_do_update(
                    index_elements=conflict_columns,
                    set_=update_dict,
                )
            else:
                stmt = stmt.on_conflict_do_nothing(index_elements=conflict_columns)

        # Execute the insert
        result = await session.execute(stmt, records)

        return {
            "inserted": result.rowcount if not self.upsert else 0,
            "updated": result.rowcount if self.upsert else 0,
            "skipped": 0,
        }

    async def delete_stale_records(
        self,
        session: AsyncSession,
        source: str,
        cutoff_date: datetime,
    ) -> int:
        """
        Delete stale records from a source older than cutoff date.

        Args:
            session: Database session
            source: Data source identifier
            cutoff_date: Records older than this will be deleted

        Returns:
            Number of records deleted
        """
        table_name = self.get_table_name()

        stmt = delete(text(table_name)).where(
            (text("source").like(source)) &
            (text("scraped_at") < cutoff_date.isoformat())
        )

        result = await session.execute(stmt)
        return result.rowcount

    async def get_existing_ids(
        self,
        session: AsyncSession,
        external_ids: List[str],
    ) -> set:
        """
        Get set of existing external IDs in the database.

        Args:
            session: Database session
            external_ids: List of external IDs to check

        Returns:
            Set of existing IDs
        """
        if not external_ids:
            return set()

        # This would be implemented by subclasses
        return set()

    async def upsert_single(
        self,
        session: AsyncSession,
        record: Dict[str, Any],
    ) -> bool:
        """
        Upsert a single record.

        Args:
            session: Database session
            record: Record to upsert

        Returns:
            True if successful
        """
        try:
            result = await self._insert_batch(session, [record])
            return (result.get("inserted", 0) + result.get("updated", 0)) > 0
        except Exception as e:
            self.logger.error(f"Failed to upsert single record: {e}")
            return False

    async def load_stream(
        self,
        records_stream: Any,
    ) -> LoadResult:
        """
        Load records from an async stream/iterator.

        Args:
            records_stream: Async iterator of records

        Returns:
            Combined LoadResult
        """
        start_time = datetime.now()
        result = LoadResult(
            table_name=self.get_table_name(),
            success=True,
        )

        batch = []
        async for record in records_stream:
            batch.append(record)

            if len(batch) >= self.batch_size:
                batch_result = await self.load_batch(batch)
                result.inserted_count += batch_result.inserted_count
                result.updated_count += batch_result.updated_count
                result.deleted_count += batch_result.deleted_count
                result.skipped_count += batch_result.skipped_count
                result.error_count += batch_result.error_count
                result.errors.extend(batch_result.errors)
                result.batch_count += 1
                batch = []

        # Load remaining records
        if batch:
            batch_result = await self.load_batch(batch)
            result.inserted_count += batch_result.inserted_count
            result.updated_count += batch_result.updated_count
            result.deleted_count += batch_result.deleted_count
            result.skipped_count += batch_result.skipped_count
            result.error_count += batch_result.error_count
            result.errors.extend(batch_result.errors)
            result.batch_count += 1

        result.duration_seconds = (datetime.now() - start_time).total_seconds()

        return result
