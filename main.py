from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from starlette.exceptions import HTTPException as StarletteHTTPException

from db.schema import Post, User
from db.session import Base, engine
from deps import SessionDep
from models import (
    PostCreate,
    PostPublicWithAuthor,
    PostUpdate,
    UserCreate,
    UserPublic,
    UserUpdate,
)

templates = Jinja2Templates(directory="templates")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    # Create database on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Cleanup on shutdown
    await engine.dispose()


app = FastAPI(lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/media", StaticFiles(directory="media"), name="media")


@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(
    request: Request, exception: StarletteHTTPException
) -> Response:
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)

    message = (
        exception.detail
        or "An error occurred. Please check your request and try again."
    )

    return templates.TemplateResponse(
        request,
        "error.jinja",
        context={
            "status_code": exception.status_code,
            "page_title": exception.status_code,
            "message": message,
        },
        status_code=exception.status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exception: RequestValidationError
) -> Response:
    if request.url.path.startswith("/api"):
        return await request_validation_exception_handler(request, exception)

    return templates.TemplateResponse(
        request,
        "error.jinja",
        context={
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "page_title": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "message": "Invalid request. Please check your input and try again.",
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


@app.get("/", include_in_schema=False, name="home")
@app.get("/posts", include_in_schema=False, name="posts")
async def home_page(
    *,
    request: Request,
    session: SessionDep,
) -> HTMLResponse:
    result = await session.execute(select(Post).options(selectinload(Post.author)))
    posts = result.scalars().all()

    return templates.TemplateResponse(
        request, "home.jinja", context={"page_title": "Home", "posts": posts}
    )


@app.get("/posts/{post_id}", include_in_schema=False)
async def post_page(
    *, request: Request, session: SessionDep, post_id: int
) -> HTMLResponse:
    result = await session.execute(
        select(Post).options(selectinload(Post.author)).where(Post.id == post_id)
    )
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    title = post.title[:50]

    return templates.TemplateResponse(
        request,
        "post.jinja",
        context={"page_title": title, "post": post},
    )


@app.get("/users/{user_id}/posts", include_in_schema=False)
async def user_posts_page(
    *, request: Request, session: SessionDep, user_id: int
) -> HTMLResponse:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    result = await session.execute(
        select(Post).options(selectinload(Post.author)).where(Post.user_id == user.id)
    )
    posts = result.scalars().all()

    return templates.TemplateResponse(
        request,
        "user_posts.jinja",
        context={
            "page_title": f"{user.username}'s Posts",
            "user": user,
            "posts": posts,
        },
    )


"""===============
=== API Routes ===
=================="""


@app.post(
    "/api/users",
    tags=["users"],
    status_code=status.HTTP_201_CREATED,
    response_model=UserPublic,
)
async def create_user(*, session: SessionDep, user: UserCreate) -> User:
    result = await session.execute(select(User).where(User.username == user.username))
    existing_user = result.scalars().first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists"
        )

    result = await session.execute(select(User).where(User.email == user.email))
    existing_user_email = result.scalars().first()
    if existing_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists"
        )

    db_user = User(**user.model_dump())

    session.add(db_user)
    await session.commit()
    await session.refresh(db_user)

    return db_user


@app.get("/api/users/{user_id}", tags=["users"], response_model=UserPublic)
async def read_user(*, session: SessionDep, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    return user


@app.get(
    "/api/users/{user_id}/posts",
    tags=["users"],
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
        select(Post).options(selectinload(Post.author)).where(Post.user_id == user.id)
    )
    posts = result.scalars().all()

    return posts


@app.patch("/api/users/{user_id}", tags=["users"], response_model=UserPublic)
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


@app.delete(
    "/api/users/{user_id}", tags=["users"], status_code=status.HTTP_204_NO_CONTENT
)
async def delete_user(*, session: SessionDep, user_id: int) -> None:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await session.delete(user)
    await session.commit()


@app.post(
    "/api/posts",
    tags=["posts"],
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


@app.get("/api/posts", tags=["posts"], response_model=list[PostPublicWithAuthor])
async def read_posts(*, session: SessionDep) -> Sequence[Post]:
    result = await session.execute(select(Post).options(selectinload(Post.author)))
    posts = result.scalars().all()

    return posts


@app.get("/api/posts/{post_id}", tags=["posts"], response_model=PostPublicWithAuthor)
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


@app.put("/api/posts/{post_id}", tags=["posts"], response_model=PostPublicWithAuthor)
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


@app.patch("/api/posts/{post_id}", tags=["posts"], response_model=PostPublicWithAuthor)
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


@app.delete(
    "/api/posts/{post_id}", tags=["posts"], status_code=status.HTTP_204_NO_CONTENT
)
async def delete_post(*, session: SessionDep, post_id: int) -> None:
    result = await session.execute(select(Post).where(Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    await session.delete(post)
    await session.commit()
