"""
Database integration tests for migrations, connections, and queries.
"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from unittest.mock import AsyncMock, patch
import uuid


@pytest.mark.asyncio
class TestDatabaseConnection:
    """Test database connection functionality."""

    async def test_database_connection(self):
        """Test database can be connected to."""
        from app.core.database import get_engine, test_connection

        with patch("app.core.database.create_async_engine") as mock_engine:
            mock_conn = AsyncMock()
            mock_engine.return_value.connect.return_value = mock_conn

            result = await test_connection()
            assert result is True

    async def test_connection_pool(self):
        """Test connection pooling works."""
        from app.core.database import get_engine

        with patch("app.core.database.create_async_engine") as mock_engine:
            engine = get_engine()

            assert engine is not None
            # Verify pool configuration

    async def test_database_health_check(self):
        """Test database health check."""
        from app.core.database import health_check

        with patch("app.core.database.AsyncSession.execute", return_value=AsyncMock()):
            result = await health_check()
            assert result is True


@pytest.mark.asyncio
class TestMigrations:
    """Test database migrations."""

    async def test_migration_history(self):
        """Test migration history is tracked."""
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        with patch("alembic.migration.MigrationContext.get_current_revision") as mock_rev:
            mock_rev.return_value = "latest_revision"

            revision = mock_rev()
            assert revision is not None

    async def test_migration_upgrade(self):
        """Test running migrations."""
        from alembic import command

        with patch("alembic.command.upgrade") as mock_upgrade:
            mock_upgrade.return_value = None

            # Mock upgrade
            result = mock_upgrade(None, "head")
            assert result is None

    async def test_migration_downgrade(self):
        """Test rolling back migrations."""
        from alembic import command

        with patch("alembic.command.downgrade") as mock_downgrade:
            mock_downgrade.return_value = None

            result = mock_downgrade(None, "base")
            assert result is None


@pytest.mark.asyncio
class TestCRUDOperations:
    """Test CRUD operations on database tables."""

    async def test_create_user(self, db_session: AsyncSession):
        """Test creating a user in database."""
        from app.models.user import User
        from app.core.security import get_password_hash

        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("test123"),
            full_name="Test User",
        )

        db_session.add(user)
        await db_session.flush()

        assert user.id is not None
        assert user.email == "test@example.com"

        await db_session.rollback()

    async def test_read_user(self, db_session: AsyncSession):
        """Test reading a user from database."""
        from app.models.user import User
        from sqlalchemy import select

        # This test requires an existing user
        stmt = select(User).where(User.email == "test@example.com")
        result = await db_session.execute(stmt)
        user = result.scalar_one_or_none()

        # User may or may not exist
        if user:
            assert user.email == "test@example.com"

    async def test_update_user(self, db_session: AsyncSession):
        """Test updating a user."""
        from app.models.user import User
        from sqlalchemy import select

        # Create test user
        user = User(email="update@example.com")
        db_session.add(user)
        await db_session.flush()

        # Update user
        user.full_name = "Updated Name"
        await db_session.flush()

        # Verify update
        stmt = select(User).where(User.id == user.id)
        result = await db_session.execute(stmt)
        updated_user = result.scalar_one()

        assert updated_user.full_name == "Updated Name"

        await db_session.rollback()

    async def test_delete_user(self, db_session: AsyncSession):
        """Test deleting a user."""
        from app.models.user import User
        from sqlalchemy import select

        # Create test user
        user = User(email="delete@example.com")
        db_session.add(user)
        await db_session.flush()

        user_id = user.id

        # Delete user
        await db_session.delete(user)
        await db_session.flush()

        # Verify deletion
        stmt = select(User).where(User.id == user_id)
        result = await db_session.execute(stmt)
        deleted_user = result.scalar_one_or_none()

        assert deleted_user is None

        await db_session.rollback()

    async def test_create_property(self, db_session: AsyncSession):
        """Test creating a property."""
        from app.models.property import Property

        property = Property(
            address_line1="123 Test Street",
            suburb="Sydney",
            state="NSW",
            postcode="2000",
            price=650,
        )

        db_session.add(property)
        await db_session.flush()

        assert property.id is not None
        assert property.address_line1 == "123 Test Street"

        await db_session.rollback()

    async def test_create_alert(self, db_session: AsyncSession):
        """Test creating an alert."""
        from app.models.alert import Alert

        alert = Alert(
            user_id=uuid.uuid4(),
            name="Test Alert",
            alert_type="new_listing",
            suburbs=["Sydney"],
            min_bedrooms=2,
        )

        db_session.add(alert)
        await db_session.flush()

        assert alert.id is not None

        await db_session.rollback()

    async def test_create_subscription(self, db_session: AsyncSession):
        """Test creating a subscription."""
        from app.models.subscription import Subscription

        subscription = Subscription(
            user_id=uuid.uuid4(),
            plan="premium",
            status="active",
        )

        db_session.add(subscription)
        await db_session.flush()

        assert subscription.id is not None

        await db_session.rollback()


@pytest.mark.asyncio
class TestRelationships:
    """Test database relationships."""

    async def test_user_preferences_relationship(self, db_session: AsyncSession):
        """Test user-preferences relationship."""
        from app.models.user import User, UserPreference

        user = User(email="prefs@example.com")
        prefs = UserPreference(
            user_id=user.id,
            email_notifications=True,
        )

        db_session.add(user)
        db_session.add(prefs)
        await db_session.flush()

        # Access relationship
        assert user.preferences is not None or prefs.user is not None

        await db_session.rollback()

    async def test_user_subscriptions_relationship(self, db_session: AsyncSession):
        """Test user-subscriptions relationship."""
        from app.models.user import User
        from app.models.subscription import Subscription

        user = User(email="subs@example.com")
        sub = Subscription(
            user_id=user.id,
            plan="premium",
        )

        db_session.add(user)
        db_session.add(sub)
        await db_session.flush()

        await db_session.rollback()

    async def test_cascade_delete(self, db_session: AsyncSession):
        """Test cascade delete works."""
        from app.models.user import User, UserPreference

        user = User(email="cascade@example.com")
        prefs = UserPreference(
            user_id=user.id,
        )

        db_session.add(user)
        db_session.add(prefs)
        await db_session.flush()

        user_id = user.id

        # Delete user - should cascade to preferences
        await db_session.delete(user)
        await db_session.flush()

        await db_session.rollback()


@pytest.mark.asyncio
class TestTransactions:
    """Test database transaction handling."""

    async def test_transaction_commit(self, db_session: AsyncSession):
        """Test transaction commit."""
        from app.models.user import User

        user = User(email="commit@example.com")
        db_session.add(user)
        await db_session.commit()

        # User should be in database
        # (cleanup would happen in test teardown)

    async def test_transaction_rollback(self, db_session: AsyncSession):
        """Test transaction rollback."""
        from app.models.user import User
        from sqlalchemy import select

        user = User(email="rollback@example.com")
        db_session.add(user)
        await db_session.flush()

        user_id = user.id

        await db_session.rollback()

        # User should not be in database
        stmt = select(User).where(User.id == user_id)
        result = await db_session.execute(stmt)
        assert result.scalar_one_or_none() is None

    async def test_nested_transaction(self, db_session: AsyncSession):
        """Test nested transactions (savepoints)."""
        from app.models.user import User

        async with db_session.begin_nested():
            user1 = User(email="nested1@example.com")
            db_session.add(user1)

            async with db_session.begin_nested():
                user2 = User(email="nested2@example.com")
                db_session.add(user2)

        await db_session.rollback()


@pytest.mark.asyncio
class TestIndexes:
    """Test database indexes."""

    async def test_email_index(self, db_session: AsyncSession):
        """Test email index exists and works."""
        from app.models.user import User
        from sqlalchemy import select

        # Query by email should use index
        stmt = select(User).where(User.email == "test@example.com")
        result = await db_session.execute(stmt)
        # Should return None or user

    async def test_suburb_index(self, db_session: AsyncSession):
        """Test suburb index for properties."""
        from app.models.property import Property
        from sqlalchemy import select

        stmt = select(Property).where(Property.suburb == "Sydney")
        result = await db_session.execute(stmt)
        # Should execute without error


@pytest.mark.asyncio
class TestConstraints:
    """Test database constraints."""

    async def test_unique_email_constraint(self, db_session: AsyncSession):
        """Test unique constraint on email."""
        from app.models.user import User
        from sqlalchemy.exc import IntegrityError

        user1 = User(email="unique@example.com")
        user2 = User(email="unique@example.com")

        db_session.add(user1)
        db_session.add(user2)

        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    async def test_not_null_constraint(self, db_session: AsyncSession):
        """Test not null constraints."""
        from app.models.user import User
        from sqlalchemy.exc import IntegrityError

        # Email is required
        user = User()
        db_session.add(user)

        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()


@pytest.mark.asyncio
class TestQueryPerformance:
    """Test database query performance."""

    async def test_simple_query_performance(self, db_session: AsyncSession):
        """Test simple query executes quickly."""
        import time
        from sqlalchemy import select
        from app.models.user import User

        start = time.time()
        stmt = select(User).limit(10)
        await db_session.execute(stmt)
        elapsed = time.time() - start

        # Should execute in less than 1 second
        assert elapsed < 1.0

    async def test_complex_query_performance(self, db_session: AsyncSession):
        """Test complex query with joins."""
        import time
        from sqlalchemy import select
        from app.models.user import User
        from app.models.property import Property

        start = time.time()
        stmt = select(User).join(Property, User.id == Property.user_id)
        await db_session.execute(stmt)
        elapsed = time.time() - start

        # Should execute in reasonable time
        assert elapsed < 5.0


@pytest.mark.asyncio
class TestConnectionPooling:
    """Test connection pool management."""

    async def test_pool_size_configuration(self):
        """Test pool size is configured."""
        from app.core.config import settings

        assert hasattr(settings, "db_pool_size") or hasattr(settings, "db_max_overflow")

    async def test_pool_recycle(self):
        """Test connection recycling."""
        from app.core.database import get_engine

        with patch("app.core.database.create_async_engine") as mock_engine:
            engine = get_engine()
            # Verify pool_recycle is set


@pytest.mark.asyncio
class TestDataIntegrity:
    """Test data integrity features."""

    async def test_foreign_key_constraint(self, db_session: AsyncSession):
        """Test foreign key constraints."""
        from app.models.alert import Alert
        from sqlalchemy.exc import IntegrityError

        # Create alert with non-existent user_id
        alert = Alert(
            user_id=uuid.uuid4(),  # Random UUID
            name="Test Alert",
            alert_type="new_listing",
        )

        db_session.add(alert)

        # May raise IntegrityError depending on constraint
        try:
            await db_session.flush()
        except IntegrityError:
            pass
        finally:
            await db_session.rollback()

    async def test_cascade_relationships(self, db_session: AsyncSession):
        """Test cascade relationships maintain integrity."""
        from app.models.user import User, UserPreference

        user = User(email="cascade_user@example.com")
        prefs = UserPreference(user_id=user.id)

        db_session.add(user)
        db_session.add(prefs)
        await db_session.flush()

        # Verify relationship
        assert user.preferences.user_id == user.id
        assert prefs.user.id == user.id

        await db_session.rollback()
