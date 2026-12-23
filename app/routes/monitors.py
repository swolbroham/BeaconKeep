from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from app.schemas.monitor import MonitorCreate, MonitorRead, MonitorUpdate
from app.db.session import get_db
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.monitor import Monitor
from typing import Annotated

"""
    Routes for the monitor:
    Post - creates a new monitor
    Read - Returns a list of monitors (limit of 10)
    Get - Returns a monitor based on the id
    Patch - Returns the same monitor (altered and refreshed)
"""

router = APIRouter() 

def get_monitor_or_404(monitor_id: int, db:Session) -> Monitor:
    '''
        get_monitor_or_404
        params:
            monitor_id : int - id of monitor to check
            db : Session - database being looked through
    '''
    monitor = db.get(Monitor, monitor_id)
    if monitor is None: 
        raise HTTPException(404, detail = "Monitor not found")
    return monitor

# Returns 201 on successful creation
@router.post("/monitors", response_model = MonitorRead, status_code = 201)
def create_monitor(monitor_in: MonitorCreate, db:Annotated[Session, Depends(get_db)]):
    monitor = Monitor(
        name = monitor_in.name,
        url = str(monitor_in.url),
        check_interval_seconds = monitor_in.check_interval_seconds,
        expected_status_code = monitor_in.expected_status_code,
        is_enabled = monitor_in.is_enabled,
        timeout_seconds = monitor_in.timeout_seconds
    )
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    return monitor

@router.get("/monitors", response_model = list[MonitorRead])
def read_monitors(
    db:Annotated[Session, Depends(get_db)],
    offset: int = Query(default = 0, ge=0),
    limit: int = Query(default=10, ge=1, le=100)
    ):
    monitors = db.scalars(select(Monitor)
                         .order_by(Monitor.id)
                         .limit(limit)
                         .offset(offset)).all()
    
    return monitors

@router.get("/monitors/{monitor_id}", response_model = MonitorRead)
def read_monitor(monitor_id : int,  db:Annotated[Session, Depends(get_db)]):
    return get_monitor_or_404(monitor_id, db)



@router.patch("/monitors/{monitor_id}", response_model= MonitorRead)
def update_monitor(monitor_id : int, monitor_in : MonitorUpdate,  db:Annotated[Session, Depends(get_db)]):
    monitor = get_monitor_or_404(monitor_id, db)
    stored_values = {
        "name":monitor.name,
        "url": monitor.url,
        "check_interval_seconds": monitor.check_interval_seconds,
        "timeout_seconds": monitor.timeout_seconds,
        "expected_status_code": monitor.expected_status_code,
        "is_enabled": monitor.is_enabled
    }

    # requested changes
    requested_changes = monitor_in.model_dump(exclude_unset = True)

    stored_values.update(requested_changes)
    try:
        validated_model = MonitorCreate.model_validate(stored_values)

    except ValidationError:
        raise HTTPException(422, detail = "Update would result in an invalid monitor configuration.")

    for key in requested_changes:
        attr = getattr(validated_model, key)
        if key == "url":
            attr = str(attr)
        setattr(monitor, key, attr)

    db.commit()
    db.refresh(monitor)
    
    return monitor

@router.delete("/monitors/{monitor_id}", status_code = 204)
def delete_monitor(monitor_id : int, db:Annotated[Session, Depends(get_db)]):
    monitor = get_monitor_or_404(monitor_id, db)
    db.delete(monitor)
    db.commit() # commit and flush the session