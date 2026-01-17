from typing import TypedDict

from fastapi import FastAPI
from fastapi.responses import HTMLResponse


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


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/posts", response_class=HTMLResponse, include_in_schema=False)
def root() -> str:
    return f"<h1>{posts[0]['title']}</h1>"


@app.get("/api/posts")
def read_posts() -> list[Post]:
    return posts
