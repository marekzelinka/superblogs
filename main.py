from typing import TypedDict

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from schemas import PostCreate, PostPublic

templates = Jinja2Templates(directory="templates")


class Post(TypedDict):
    id: int
    author: str
    title: str
    content: str
    date_posted: str


posts: list[Post] = [
    {
        "id": 1,
        "author": "Corey Schafer",
        "title": "FastAPI is Awesome",
        "content": "This framework is really easy to use and super fast.",
        "date_posted": "April 20, 2026",
    },
    {
        "id": 2,
        "author": "Jane Doe",
        "title": "Python is Great for Web Development",
        "content": "Python is great for web development with FastAPI",
        "date_posted": "April 22, 2026",
    },
]


app = FastAPI()


@app.exception_handler(StarletteHTTPException)
def general_http_exception_handler(
    request: Request, exception: StarletteHTTPException
) -> JSONResponse | HTMLResponse:
    message = (
        exception.detail
        or "An error occurred. Please check your request and try again."
    )

    if request.url.path.startswith("/api"):
        return JSONResponse(
            status_code=exception.status_code, content={"detail": message}
        )

    return templates.TemplateResponse(
        request,
        "error.jinja",
        context={
            "status_code": exception.status_code,
            "title": exception.status_code,
            "message": message,
        },
        status_code=exception.status_code,
    )


@app.exception_handler(RequestValidationError)
def validation_exception_handler(
    request: Request, exception: RequestValidationError
) -> JSONResponse | HTMLResponse:
    if request.url.path.startswith("/api"):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exception.errors()},
        )

    return templates.TemplateResponse(
        request,
        "error.jinja",
        context={
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "message": "Invalid request. Please check your input and try again.",
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False, name="home")
@app.get("/posts", include_in_schema=False, name="posts")
def home_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "home.jinja", context={"title": "Postts", "posts": posts}
    )


@app.get("/posts/{post_id}", include_in_schema=False)
def post_page(request: Request, post_id: int) -> HTMLResponse:
    for post in posts:
        if post.get("id") == post_id:
            title = post["title"][:50]
            return templates.TemplateResponse(
                request,
                "post.jinja",
                context={"title": title, "post": post},
            )

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")


"""===============
=== API Routes ===
=================="""


@app.post("/api/posts", status_code=status.HTTP_201_CREATED, response_model=PostPublic)
def create_post(post: PostCreate) -> Post:
    new_id = max(post["id"] for post in posts) + 1 if posts else 1
    new_post: Post = {
        "id": new_id,
        "author": post.author,
        "title": post.title,
        "content": post.content,
        "date_posted": "April 23, 2025",
    }
    posts.append(new_post)
    return new_post


@app.get("/api/posts", response_model=list[PostPublic])
def read_posts() -> list[Post]:
    return posts


@app.get("/api/posts/{post_id}", response_model=PostPublic)
def read_post(post_id: int) -> Post:
    for post in posts:
        if post.get("id") == post_id:
            return post
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
