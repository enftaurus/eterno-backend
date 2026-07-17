from fastapi import APIRouter, HTTPException
from repositories.contest_repository import ContestRepository

router = APIRouter(
    prefix="/contests",
    tags=["contests"]
)

@router.get("/this-month")
async def get_contests_this_month():
    """
    Returns all programming contests starting in the current calendar month.
    """
    try:
        repo = ContestRepository()
        contests = await repo.get_contests_for_current_month()
        return contests
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
