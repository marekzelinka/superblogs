from collections.abc import Sequence
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from config import settings
from deps import CurrentUserDep, SessionDep
from models import (
    PostPublicWithAuthor,
    Token,
    UserCreate,
    UserPrivate,
    UserPublic,
    UserUpdate,
)
from schema import Post, User
from security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=UserPrivate,
)
async def create_user(*, session: SessionDep, user: UserCreate) -> User:
    result = await session.execute(
        select(User).where(func.lower(User.username) == user.username.lower())
    )
    duplicate_username_user = result.scalars().first()
    if duplicate_username_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists"
        )

    result = await session.execute(
        select(User).where(func.lower(User.email) == user.email.lower())
    )
    duplicate_email_user = result.scalars().first()
    if duplicate_email_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists"
        )

    db_user = User(
        username=user.username,
        email=user.email.lower(),
        password_hash=hash_password(user.password),
    )

    session.add(db_user)
    await session.commit()
    await session.refresh(db_user)

    return db_user


@router.post("/token")
async def login_for_access_token(
    *,
    session: SessionDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    # Look up user by email (case-insensitive)
    # Note: OAuth2PasswordRequestForm uses "username" field, but we treat it as email
    result = await session.execute(
        select(User).where(
            func.lower(User.email) == form_data.username.lower(),
        ),
    )
    user = result.scalars().first()

    # Verify user exists and password is correct
    # Don't reveal which one failed (security best practice)
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create access token with user id as subject
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=access_token_expires,
    )

    return Token(access_token=access_token, token_type="bearer")


@router.get("/me", response_model=UserPrivate)
async def read_current_user(*, current_user: CurrentUserDep) -> User:
    return current_user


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


@router.patch("/{user_id}", response_model=UserPrivate)
async def update_user(
    *, session: SessionDep, current_user: CurrentUserDep, user_id: int, user: UserUpdate
) -> User:
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this user",
        )

    result = await session.execute(select(User).where(User.id == user_id))
    db_user = result.scalars().first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if user.username and user.username.lower() != db_user.username.lower():
        result = await session.execute(
            select(User).where(func.lower(User.username) == user.username.lower())
        )
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Username already exists"
            )

    if user.email and user.email.lower() != db_user.email.lower():
        result = await session.execute(
            select(User).where(func.lower(User.email) == user.email.lower())
        )
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Email already exists"
            )

    if user.username is not None:
        db_user.username = user.username
    if user.email is not None:
        db_user.email = user.email.lower()
    if user.image_file is not None:
        db_user.image_file = user.image_file

    await session.commit()
    await session.refresh(db_user)

    return db_user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    *, session: SessionDep, current_user: CurrentUserDep, user_id: int
) -> None:
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this user",
        )

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await session.delete(user)
    await session.commit()
