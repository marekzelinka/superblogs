from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from deps import SessionDep
from schema import Post, User

templates = Jinja2Templates(directory="templates")


router = APIRouter()


@router.get("/", name="home")
@router.get("/posts", name="posts")
async def home_page(
    *,
    request: Request,
    session: SessionDep,
) -> HTMLResponse:
    result = await session.execute(
        select(Post)
        .options(selectinload(Post.author))
        .order_by(Post.date_posted.desc())
    )
    posts = result.scalars().all()

    return templates.TemplateResponse(
        request, "home.jinja", context={"page_title": "Home", "posts": posts}
    )


@router.get("/posts/{post_id}")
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


@router.get("/users/{user_id}/posts")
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
        select(Post)
        .options(selectinload(Post.author))
        .where(Post.user_id == user.id)
        .order_by(Post.date_posted.desc())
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


@router.get("/login")
async def login_page(*, request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "login.jinja",
        context={
            "title": "Login",
        },
    )


@router.get("/register")
async def register_page(*, request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "register.jinja",
        context={"title": "Register"},
    )


@router.get("/account")
async def account_page(*, request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "account.jinja",
        context={"title": "Account"},
    )
