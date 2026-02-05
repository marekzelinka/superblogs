from datetime import UTC, datetime
from functools import partial

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(
        String(length=50), nullable=False, unique=True
    )
    email: Mapped[str] = mapped_column(String(length=120), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(length=200), nullable=False)
    image_file: Mapped[str | None] = mapped_column(
        String(200), default=None, nullable=True
    )

    posts: Mapped[list[Post]] = relationship(
        back_populates="author", cascade="all, delete-orphan"
    )

    @property
    def image_path(self) -> str:
        return (
            f"/media/profile_pics/{self.image_file}"
            if self.image_file
            else "/static/profile_pics/default.jpg"
        )


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(length=100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    date_posted: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=partial(datetime.now, tz=UTC)
    )

    author: Mapped[User] = relationship(back_populates="posts")
