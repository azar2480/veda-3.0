from pydantic import BaseModel
from typing import Optional

class UserSignupRequest(BaseModel):
    user_name: str
    email: str
    password: str

class UserLoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = False

class UserResponse(BaseModel):
    id: int
    user_name: str
    email: str
    created_on: Optional[str]
    is_email_verified: bool
    is_active: bool
    is_verification_email_sent: bool

class UserForgotPasswordRequest(BaseModel):
    email: str

class UserResetPasswordRequest(BaseModel):
    token: str
    new_password: str

class UserResendVerificationRequest(BaseModel):
    email: str
