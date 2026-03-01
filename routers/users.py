from collections.abc import Sequence
from datetime import timedelta
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordRequestForm
from PIL import UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from config import config
from deps import CurrentUserDep, SessionDep
from models import (
    PostPublicWithAuthor,
    Token,
    UserCreate,
    UserPrivate,
    UserPublic,
    UserUpdate,
)
from profile_pics import delete_profile_image, process_profile_image
from schema import Post, User
from security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=UserPrivate,
)
async def create_user(*, session: SessionDep, user: UserCreate) -> User:
    duplicate_username_user = await session.scalar(
        select(User).where(func.lower(User.username) == user.username.lower())
    )
    if duplicate_username_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists"
        )

    duplicate_email_user = await session.scalar(
        select(User).where(func.lower(User.email) == user.email.lower())
    )
    if duplicate_email_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists"
        )

    db_user = User(
        **user.model_dump(exclude={"email", "password"}),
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
    user = await session.scalar(
        select(User).where(
            func.lower(User.email) == form_data.username.lower(),
        ),
    )

    # Verify user exists and password is correct
    # Don't reveal which one failed (security best practice)
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create access token with user id as subject
    access_token_expires = timedelta(minutes=config.access_token_expire_minutes)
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
    user = await session.get(User, user_id)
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
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    result = await session.scalars(
        select(Post)
        .options(selectinload(Post.author))
        .where(Post.user_id == user_id)
        .order_by(Post.date_posted.desc())
    )
    posts = result.all()

    return posts


@router.patch("/me", response_model=UserPrivate)
async def update_user(
    *, session: SessionDep, current_user: CurrentUserDep, user: UserUpdate
) -> User:
    if (
        user.username is not None
        and user.username.lower() != current_user.username.lower()
    ):
        existing_user = await session.scalar(
            select(User).where(func.lower(User.username) == user.username.lower())
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Username already exists"
            )

    if user.email is not None and user.email.lower() != current_user.email.lower():
        existing_user = await session.scalar(
            select(User).where(func.lower(User.email) == user.email.lower())
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Email already exists"
            )

    if user.username is not None:
        current_user.username = user.username
    if user.email is not None:
        current_user.email = user.email.lower()
    if user.image_file is not None:
        current_user.image_file = user.image_file

    await session.commit()
    await session.refresh(current_user)

    return current_user


@router.patch("/me/picture", response_model=UserPrivate)
async def upload_user_profile_picture(
    *,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    current_user: CurrentUserDep,
    file: UploadFile,
) -> User:
    content = await file.read()

    if len(content) > config.max_upload_size_in_bytes:
        max_upload_size_in_mb = config.max_upload_size_in_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size is {max_upload_size_in_mb}MB",
        )

    try:
        new_filename = await run_in_threadpool(process_profile_image, content)
    except UnidentifiedImageError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Invalid image file. "
                "Please upload a valid image (JPEG, PNG, GIF, WebP)",
            ),
        ) from err

    old_filename = current_user.image_file

    current_user.image_file = new_filename

    await session.commit()
    await session.refresh(current_user)

    # **Only** delete the old profile picture after we successfuly commit the update to
    # the database with the new profile picture. If the database commit fails, and we
    # delete the old profile picture before, we could end up with a broken url.
    if old_filename:
        background_tasks.add_task(delete_profile_image, old_filename)

    return current_user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    *,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> None:
    old_filename = current_user.image_file

    await session.delete(current_user)
    await session.commit()

    # Delete user profile picture after user deletion is successful
    if old_filename:
        background_tasks.add_task(delete_profile_image, old_filename)


@router.delete("/me/picture", response_model=UserPrivate)
async def delete_user_picture(
    *,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> User:
    old_filename = current_user.image_file
    if old_filename is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No profile picture to delete",
        )

    current_user.image_file = None

    await session.commit()
    await session.refresh(current_user)

    background_tasks.add_task(delete_profile_image, old_filename)

    return current_user
