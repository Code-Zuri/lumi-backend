from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from app.core.dependencies import get_current_user
from app.models.event import EventCreate, EventUpdate, EventOut
from app.db.mongodb import events_collection, event_helper

router = APIRouter()



@router.get("/", response_model=List[EventOut])
async def get_events(
    start: str | None = None,
    end: str | None = None,
    current_user: dict = Depends(get_current_user)
):
    query = {"user_id": ObjectId(current_user["_id"])}
    if start and end:
        start_dt = datetime.fromisoformat(start)
        end_dt = datetime.fromisoformat(end)
        query["start_datetime"] = {"$gte": start_dt, "$lte": end_dt}
    elif start:
        start_dt = datetime.fromisoformat(start)
        query["start_datetime"] = {"$gte": start_dt}
    
    cursor = events_collection.find(query).sort("start_datetime", 1)
    events = []
    async for event in cursor:
        events.append(event_helper(event))
    return events

@router.post("/", response_model=EventOut, status_code=status.HTTP_201_CREATED)
async def create_event(event: EventCreate, current_user: dict = Depends(get_current_user)):
    event_dict = event.dict()
    event_dict["user_id"] = ObjectId(current_user["_id"])
    event_dict["created_at"] = datetime.now(timezone.utc)
    # Si no se proporciona end_datetime, establecer una duración de 1 hora por defecto
    if not event_dict.get("end_datetime"):
        event_dict["end_datetime"] = event_dict["start_datetime"] + timedelta(hours=1)
    
    result = await events_collection.insert_one(event_dict)
    new_event = await events_collection.find_one({"_id": result.inserted_id})
    return event_helper(new_event)

@router.put("/{event_id}", response_model=EventOut)
async def update_event(event_id: str, update: EventUpdate, current_user: dict = Depends(get_current_user)):
    event = await events_collection.find_one({"_id": ObjectId(event_id), "user_id": ObjectId(current_user["_id"])})
    if not event:
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    
    update_data = update.dict(exclude_unset=True)
    if update_data:
        await events_collection.update_one({"_id": ObjectId(event_id)}, {"$set": update_data})
    
    updated_event = await events_collection.find_one({"_id": ObjectId(event_id)})
    return event_helper(updated_event)

@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(event_id: str, current_user: dict = Depends(get_current_user)):
    result = await events_collection.delete_one({"_id": ObjectId(event_id), "user_id": ObjectId(current_user["_id"])})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Evento no encontrado")


