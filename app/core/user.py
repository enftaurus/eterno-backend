from pydantic import BaseModel
from pydantic import EmailStr
from pydantic import Field
from pydantic import constr
from pydantic import validator
class User(BaseModel):
    name:str
    email:EmailStr
    college_name:str
    roll_no:str
    branch:str
    graduation_year:int

class platform_usernames(BaseModel):
    github:constr(max_length=39) = Field(..., description="GitHub username")
    leetcode:constr(max_length=39) = Field(..., description="LeetCode username")
    codeforces:constr(max_length=39) = Field(..., description="Codeforces username")
    codechef:constr(max_length=39) = Field(..., description="CodeChef username")

