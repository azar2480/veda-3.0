import datetime

from openai import BaseModel
from typing import Optional, List
from datetime import datetime

# Request model
class SearchRequest(BaseModel):
    EntryId:str="0"
    system_message: str=""
    query: str=""
    user_products:str=""
    context:str=""
    SearchInDocument:int=0
    top_k: int = 5
    is_user_module_include:bool=False
    filterId:int=0
    AgentId:int=0
    user_id: int = 0
    document_ids: Optional[List[int]] = None

#Response model
class SearchResponse(BaseModel):
    ResponseScore:float=0
    Response:str=""
    answerTokens:int=0
    queryTokens: int=0
    QueryPromptTokens: int = 0
    QueryCompletionTokens: int = 0
    AnswerPromptTokens:int=0
    AnswerCompletionTokens:int=0
    query:str=""
    FineTuneQuery:str = ""
    chatSessionName:str=""
    AnalysisSummary:str=""

class Filter(BaseModel):
    filter_id: int=0
    filter_name_id: int=0
    user_id: int=0
    created_on: Optional[datetime] = None
    top_records: int=0
    vector_weight: float=0
    keyword_weight: float=0

class FeedbackRequest(BaseModel):
    entry_id: int
    user_id: int
    project_id: int
    liked: bool
    disliked: bool
    question: str
    dislike_reason: Optional[str] = None

