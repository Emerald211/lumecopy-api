from contextlib import asynccontextmanager
from random import randint
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.exceptions import HTTPException 
from typing import Annotated, Any
from fastapi.params import Depends
from pydantic import BaseModel
from sqlmodel import Field, SQLModel, Session, create_engine, select

class Campaign(SQLModel, table=True):
    campaign_id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    due_date: datetime | None= Field(default=None, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=True, index=True)

sqlite_file = "database.db"
sqlite_url = f"sqlite:///{sqlite_file}" 

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)
    
def get_session():
    with Session(engine) as session:
        yield session

SessionDep = Annotated[Session, Depends(get_session)]

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        if not session.exec(select(Campaign)).first():
            sample_campaigns = [
                Campaign(name="Campaign 1", due_date=datetime(2024, 12, 31)),
                Campaign(name="Campaign 2", due_date=datetime(2025, 1, 15)),
                Campaign(name="Campaign 3", due_date=datetime(2025, 2, 28)),
            ]
            session.add_all(sample_campaigns)
            session.commit()
    yield

app = FastAPI(root_path="/api/v1", lifespan=lifespan)

@app.get("/")
async def root():
    return {"message": "Hello, World!"}


class CampaignResponse(BaseModel):
    campaigns: list[Campaign]


@app.get("/campaigns", response_model=CampaignResponse)
async def get_campaigns(session: SessionDep ):
    campaigns = session.exec(select(Campaign)).all()
    return {"campaigns": campaigns}

@app.get("/campaigns/{campaign_id}")
async def get_campaign_by_id(campaign_id: int, session: SessionDep):
    campaigns = session.exec(select(Campaign)).all()
    
    for i, campaign in enumerate(campaigns):
        if campaign.campaign_id == campaign_id:
            return {"campaign": campaign}
        
    raise HTTPException(status_code=404, detail="Campaign not found")
    

@app.post("/create-campaign")
async def create_campaign(body: dict[str, Any], session: SessionDep):
    new_campaign = Campaign(
        name=body.get("name"),
        due_date=body.get("due_date"),
    )
    
    session.add(new_campaign)
    session.commit()
    session.refresh(new_campaign)
    
    return {"message": "Campaign created successfully", "campaign": new_campaign}

@app.put("/campaigns/{campaign_id}")
async def update_campaign(campaign_id: int, body: dict[str, Any], session: SessionDep):
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    campaign.name = body.get("name", campaign.name)
    campaign.due_date = body.get("due_date", campaign.due_date)
    
    session.add(campaign)
    session.commit()
    session.refresh(campaign)
    
    return {"message": "Campaign updated successfully", "campaign": campaign}

@app.delete("/campaigns/{campaign_id}")
async def delete_campaign(campaign_id: int, session: SessionDep):
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    session.delete(campaign)
    session.commit()
    
    return {"message": "Campaign deleted successfully"}
        
        

