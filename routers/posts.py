from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from db.schema import Post, User
from deps import SessionDep
from models import (
    PostCreate,
    PostPublicWithAuthor,
    PostUpdate,
)

router = APIRouter(prefix="/api/posts", tags=["posts"])


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=PostPublicWithAuthor,
)
async def create_post(*, session: SessionDep, post: PostCreate) -> Post:
    result = await session.execute(select(User).where(User.id == post.user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    db_post = Post(**post.model_dump(), date_posted=datetime.now(tz=UTC))

    session.add(db_post)
    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.get("/", response_model=list[PostPublicWithAuthor])
async def read_posts(*, session: SessionDep) -> Sequence[Post]:
    result = await session.execute(
        select(Post)
        .options(selectinload(Post.author))
        .order_by(Post.date_posted.desc())
    )
    posts = result.scalars().all()

    return posts


@router.get("/{post_id}", response_model=PostPublicWithAuthor)
async def read_post(*, session: SessionDep, post_id: int) -> Post:
    result = await session.execute(
        select(Post).options(selectinload(Post.author)).where(Post.id == post_id)
    )
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    return post


@router.put("/{post_id}", response_model=PostPublicWithAuthor)
async def update_full_post(
    *, session: SessionDep, post_id: int, post: PostCreate
) -> Post:
    result = await session.execute(select(Post).where(Post.id == post_id))
    db_post = result.scalars().first()
    if not db_post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if post.user_id != db_post.user_id:
        result = await session.execute(select(User).where(User.id == post.user_id))
        user = result.scalars().first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
            )

    db_post.title = post.title
    db_post.content = post.content
    db_post.user_id = post.user_id

    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.patch("/{post_id}", response_model=PostPublicWithAuthor)
async def update_post(*, session: SessionDep, post_id: int, post: PostUpdate) -> Post:
    result = await session.execute(select(Post).where(Post.id == post_id))
    db_post = result.scalars().first()
    if not db_post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    post_data = post.model_dump(exclude_unset=True)
    for field, value in post_data.items():
        setattr(db_post, field, value)

    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(*, session: SessionDep, post_id: int) -> None:
    result = await session.execute(select(Post).where(Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    await session.delete(post)
    await session.commit()
