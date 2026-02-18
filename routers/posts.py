from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from deps import CurrentUserDep, SessionDep
from models import (
    PostCreate,
    PostPublicWithAuthor,
    PostUpdate,
)
from schema import Post

router = APIRouter(prefix="/api/posts", tags=["posts"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=PostPublicWithAuthor,
)
async def create_post(
    *, session: SessionDep, current_user: CurrentUserDep, post: PostCreate
) -> Post:
    db_post = Post(
        **post.model_dump(), user_id=current_user.id, date_posted=datetime.now(tz=UTC)
    )

    session.add(db_post)

    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.get("", response_model=list[PostPublicWithAuthor])
async def read_posts(*, session: SessionDep) -> Sequence[Post]:
    result = await session.scalars(
        select(Post)
        .options(selectinload(Post.author))
        .order_by(Post.date_posted.desc())
    )
    posts = result.all()

    return posts


@router.get("/{post_id}", response_model=PostPublicWithAuthor)
async def read_post(*, session: SessionDep, post_id: int) -> Post:
    post = await session.get(Post, post_id, options=[selectinload(Post.author)])
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    return post


@router.put("/{post_id}", response_model=PostPublicWithAuthor)
async def update_full_post(
    *, session: SessionDep, current_user: CurrentUserDep, post_id: int, post: PostCreate
) -> Post:
    db_post = await session.get(Post, post_id)
    if not db_post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if db_post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post",
        )

    post_data = post.model_dump()
    for field, value in post_data.items():
        setattr(db_post, field, value)

    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.patch("/{post_id}", response_model=PostPublicWithAuthor)
async def update_post(
    *, session: SessionDep, current_user: CurrentUserDep, post_id: int, post: PostUpdate
) -> Post:
    db_post = await session.get(Post, post_id)
    if not db_post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if db_post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post",
        )

    post_data = post.model_dump(exclude_unset=True)
    for field, value in post_data.items():
        setattr(db_post, field, value)

    await session.commit()
    await session.refresh(db_post, attribute_names=["author"])

    return db_post


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    *, session: SessionDep, current_user: CurrentUserDep, post_id: int
) -> None:
    post = await session.get(Post, post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if current_user.id != post.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this post",
        )

    await session.delete(post)
    await session.commit()
