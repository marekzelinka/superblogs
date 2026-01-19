from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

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
from routers import posts, users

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

app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(posts.router, prefix="/api/posts", tags=["posts"])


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
