from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from db.schema import Post, User
from deps import SessionDep
from models import PostPublicWithAuthor, UserCreate, UserPublic, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=UserPublic,
)
async def create_user(*, session: SessionDep, user: UserCreate) -> User:
    result = await session.execute(select(User).where(User.username == user.username))
    duplicate_username_user = result.scalars().first()
    if duplicate_username_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists"
        )

    result = await session.execute(select(User).where(User.email == user.email))
    duplicate_email_user = result.scalars().first()
    if duplicate_email_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists"
        )

    db_user = User(**user.model_dump())

    session.add(db_user)
    await session.commit()
    await session.refresh(db_user)

    return db_user


@router.get("/{user_id}", response_model=UserPublic)
async def read_user(*, session: SessionDep, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    return user


@router.get(
    "/{user_id}/posts",
    response_model=list[PostPublicWithAuthor],
)
async def read_user_posts(*, session: SessionDep, user_id: int) -> Sequence[Post]:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    result = await session.execute(
        select(Post)
        .options(selectinload(Post.author))
        .where(Post.user_id == user.id)
        .order_by(Post.date_posted.desc())
    )
    posts = result.scalars().all()

    return posts


@router.patch("/{user_id}", response_model=UserPublic)
async def update_user(*, session: SessionDep, user_id: int, user: UserUpdate) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    db_user = result.scalars().first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if user.username and user.username != db_user.username:
        result = await session.execute(
            select(User).where(User.username == user.username)
        )
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Username already exists"
            )

    if user.email and user.email != db_user.email:
        result = await session.execute(select(User).where(User.email == user.email))
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Email already exists"
            )

    user_data = user.model_dump(exclude_unset=True)
    for field, value in user_data.items():
        setattr(db_user, field, value)

    await session.commit()
    await session.refresh(db_user)

    return db_user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(*, session: SessionDep, user_id: int) -> None:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await session.delete(user)
    await session.commit()
