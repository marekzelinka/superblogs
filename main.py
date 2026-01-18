from typing import TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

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

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False, name="home")
@app.get("/posts", include_in_schema=False, name="posts")
def root(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "home.html", context={"title": "Postts", "posts": posts}
    )


@app.get("/api/posts")
def read_posts() -> list[Post]:
    return posts
