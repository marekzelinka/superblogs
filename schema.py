from datetime import UTC, datetime
from functools import partial

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(length=50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(length=120), unique=True, index=True)
    password_hash: Mapped[str]
    image_file: Mapped[str | None] = mapped_column(String(length=200))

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

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(length=100))
    content: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    date_posted: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=partial(datetime.now, tz=UTC),
        server_default=func.now(),
    )

    author: Mapped[User] = relationship(back_populates="posts")
