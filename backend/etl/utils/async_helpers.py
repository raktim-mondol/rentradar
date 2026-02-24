"""
Async helper utilities for ETL pipeline.

Provides functions for managing concurrent async operations,
batch processing, and gathering results with concurrency control.
"""
import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from typing import (
    Any,
    AsyncGenerator,
    Awaitable,
    Callable,
    Coroutine,
    Dict,
    List,
    Optional,
    TypeVar,
    Union,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


@dataclass
class TaskResult:
    """Result of an async task execution."""

    task_id: str
    success: bool
    result: Optional[Any] = None
    error: Optional[Exception] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    retry_count: int = 0

    @property
    def duration(self) -> Optional[timedelta]:
        """Get duration as timedelta."""
        if self.started_at and self.completed_at:
            return self.completed_at - self.started_at
        return None


@dataclass
class BatchStats:
    """Statistics for batch processing operations."""

    total_items: int = 0
    processed_items: int = 0
    succeeded_items: int = 0
    failed_items: int = 0
    skipped_items: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    errors: List[Exception] = field(default_factory=list)

    @property
    def duration_seconds(self) -> Optional[float]:
        """Get total duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    @property
    def success_rate(self) -> float:
        """Get success rate as percentage."""
        if self.processed_items == 0:
            return 0.0
        return (self.succeeded_items / self.processed_items) * 100

    def add_error(self, error: Exception) -> None:
        """Add an error to the stats, keeping only the last 100."""
        self.errors.append(error)
        if len(self.errors) > 100:
            self.errors = self.errors[-100:]


class AsyncTaskManager:
    """
    Manager for async task execution with monitoring and control.

    Provides capabilities for running tasks concurrently, tracking results,
    and managing task lifecycle.
    """

    def __init__(self, max_concurrent: int = 10):
        """
        Initialize the task manager.

        Args:
            max_concurrent: Maximum number of concurrent tasks
        """
        self.max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._tasks: Dict[str, asyncio.Task] = {}
        self._results: Dict[str, TaskResult] = {}
        self._lock = asyncio.Lock()

    async def submit(
        self,
        task_id: str,
        coro: Coroutine[Any, Any, T],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Submit a task for execution.

        Args:
            task_id: Unique identifier for the task
            coro: Coroutine to execute
            metadata: Optional metadata to attach to the task

        Returns:
            The task_id
        """
        async with self._lock:
            if task_id in self._tasks:
                raise ValueError(f"Task {task_id} already exists")

            task = asyncio.create_task(self._run_task(task_id, coro, metadata))
            self._tasks[task_id] = task
            return task_id

    async def _run_task(
        self,
        task_id: str,
        coro: Coroutine[Any, Any, T],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> T:
        """
        Run a task with monitoring and tracking.

        Args:
            task_id: Unique identifier for the task
            coro: Coroutine to execute
            metadata: Optional metadata

        Returns:
            The result of the coroutine
        """
        async with self._semaphore:
            result = TaskResult(
                task_id=task_id,
                success=False,
                started_at=datetime.now(),
            )
            self._results[task_id] = result

            try:
                logger.debug(f"Task {task_id} starting")
                result.result = await coro
                result.success = True
                logger.debug(f"Task {task_id} completed successfully")
            except Exception as e:
                result.error = e
                logger.exception(f"Task {task_id} failed: {e}")
                raise
            finally:
                result.completed_at = datetime.now()
                if result.started_at:
                    result.duration_seconds = (
                        result.completed_at - result.started_at
                    ).total_seconds()

        return result.result

    async def get_result(self, task_id: str, timeout: Optional[float] = None) -> TaskResult:
        """
        Get the result of a task, waiting if necessary.

        Args:
            task_id: Task identifier
            timeout: Optional timeout in seconds

        Returns:
            TaskResult object
        """
        if task_id not in self._tasks:
            raise KeyError(f"Task {task_id} not found")

        task = self._tasks[task_id]

        try:
            await asyncio.wait_for(task, timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"Task {task_id} timed out after {timeout}s")
            raise

        return self._results.get(task_id, TaskResult(task_id=task_id, success=False))

    async def wait_all(self, timeout: Optional[float] = None) -> Dict[str, TaskResult]:
        """
        Wait for all submitted tasks to complete.

        Args:
            timeout: Optional timeout in seconds

        Returns:
            Dictionary of task_id to TaskResult
        """
        if not self._tasks:
            return {}

        tasks = list(self._tasks.values())
        await asyncio.wait(asyncio.as_completed(tasks), timeout=timeout)

        return self._results.copy()

    async def cancel_all(self) -> int:
        """
        Cancel all pending tasks.

        Returns:
            Number of tasks cancelled
        """
        cancelled = 0
        async with self._lock:
            for task_id, task in self._tasks.items():
                if not task.done():
                    task.cancel()
                    cancelled += 1

        logger.info(f"Cancelled {cancelled} tasks")
        return cancelled

    def get_stats(self) -> Dict[str, Any]:
        """
        Get current statistics.

        Returns:
            Dictionary of statistics
        """
        return {
            "total_submitted": len(self._tasks),
            "pending": sum(1 for t in self._tasks.values() if not t.done()),
            "completed": sum(1 for t in self._tasks.values() if t.done()),
            "max_concurrent": self.max_concurrent,
            "results": {
                "succeeded": sum(1 for r in self._results.values() if r.success),
                "failed": sum(1 for r in self._results.values() if not r.success),
            },
        }


async def gather_with_concurrency(
    coros: List[Coroutine[Any, Any, T]],
    max_concurrent: int = 10,
    return_exceptions: bool = False,
) -> List[Any]:
    """
    Gather coroutines with concurrency control.

    Args:
        coros: List of coroutines to execute
        max_concurrent: Maximum number of concurrent executions
        return_exceptions: Whether to return exceptions instead of raising

    Returns:
        List of results in the same order as input coros
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def run_with_semaphore(coro: Coroutine[Any, Any, T]) -> Any:
        async with semaphore:
            return await coro

    limited_coros = [run_with_semaphore(c) for c in coros]
    return await asyncio.gather(*limited_coros, return_exceptions=return_exceptions)


async def batch_process_async(
    items: List[T],
    process_fn: Callable[[List[T]], Awaitable[List[R]]],
    batch_size: int = 100,
    max_concurrent: int = 5,
    show_progress: bool = False,
) -> BatchStats:
    """
    Process items in batches asynchronously.

    Args:
        items: List of items to process
        process_fn: Async function that processes a batch of items
        batch_size: Number of items per batch
        max_concurrent: Maximum concurrent batches
        show_progress: Whether to log progress

    Returns:
        BatchStats with processing statistics
    """
    stats = BatchStats(total_items=len(items), started_at=datetime.now())

    # Split into batches
    batches = [items[i : i + batch_size] for i in range(0, len(items), batch_size)]
    logger.info(f"Processing {len(items)} items in {len(batches)} batches")

    async def process_batch(batch: List[T]) -> List[R]:
        """Process a single batch."""
        try:
            result = await process_fn(batch)
            stats.succeeded_items += len(batch)
            return result
        except Exception as e:
            stats.failed_items += len(batch)
            stats.add_error(e)
            logger.exception(f"Batch processing failed: {e}")
            raise

    # Process batches concurrently
    manager = AsyncTaskManager(max_concurrent=max_concurrent)

    for i, batch in enumerate(batches):
        task_id = f"batch_{i}"
        await manager.submit(task_id, process_batch(batch))

        if show_progress and i % 10 == 0:
            logger.info(f"Submitted {i + 1}/{len(batches)} batches")

    # Wait for all to complete
    await manager.wait_all()

    stats.processed_items = stats.total_items
    stats.completed_at = datetime.now()

    logger.info(
        f"Batch processing complete: "
        f"{stats.succeeded_items}/{stats.total_items} succeeded "
        f"({stats.success_rate:.1f}%) in {stats.duration_seconds:.1f}s"
    )

    return stats


async def async_retry(
    coro_fn: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    initial_delay: float = 1.0,
    backoff_multiplier: float = 2.0,
    max_delay: float = 60.0,
    retryable_exceptions: tuple = (Exception,),
) -> T:
    """
    Retry an async coroutine with exponential backoff.

    Args:
        coro_fn: Function that returns the coroutine to retry
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay between retries in seconds
        backoff_multiplier: Multiplier for exponential backoff
        max_delay: Maximum delay between retries
        retryable_exceptions: Exception types that are retryable

    Returns:
        The result of the coroutine

    Raises:
        The last exception if all retries fail
    """
    last_exception = None
    delay = initial_delay

    for attempt in range(max_retries + 1):
        try:
            return await coro_fn()
        except retryable_exceptions as e:
            last_exception = e

            if attempt < max_retries:
                logger.warning(
                    f"Attempt {attempt + 1}/{max_retries + 1} failed: {e}. "
                    f"Retrying in {delay:.1f}s"
                )
                await asyncio.sleep(delay)
                delay = min(delay * backoff_multiplier, max_delay)
            else:
                logger.error(
                    f"All {max_retries + 1} attempts failed. Last error: {e}"
                )

    raise last_exception


def async_timedelta(
    timeout_seconds: float,
    exception_type: type = TimeoutError,
):
    """
    Decorator to add timeout to async functions.

    Args:
        timeout_seconds: Timeout in seconds
        exception_type: Exception type to raise on timeout
    """

    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            try:
                return await asyncio.wait_for(func(*args, **kwargs), timeout_seconds)
            except asyncio.TimeoutError:
                raise exception_type(
                    f"Function {func.__name__} timed out after {timeout_seconds}s"
                )

        return wrapper

    return decorator


async def async_generator_to_list(
    gen: AsyncGenerator[T, None],
    max_items: Optional[int] = None,
) -> List[T]:
    """
    Convert an async generator to a list.

    Args:
        gen: Async generator
        max_items: Maximum number of items to collect

    Returns:
        List of items
    """
    result = []
    async for item in gen:
        result.append(item)
        if max_items and len(result) >= max_items:
            break
    return result


async def chunked_async_iterator(
    items: List[T],
    chunk_size: int,
) -> AsyncGenerator[List[T], None]:
    """
    Yield chunks of items asynchronously.

    Args:
        items: List of items to chunk
        chunk_size: Size of each chunk

    Yields:
        Chunks of items
    """
    for i in range(0, len(items), chunk_size):
        yield items[i : i + chunk_size]
        # Yield control to event loop
        await asyncio.sleep(0)
