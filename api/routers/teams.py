from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from api.auth import require_roles
from api.database import get_db
from api.models import Team, TeamMember, Employee
from api.schemas.team import TeamCreate, TeamUpdate, TeamMemberCreate, TeamResponse, TeamMemberResponse

router = APIRouter(prefix="/teams", tags=["teams"])


def _enrich(team: Team) -> TeamResponse:
    resp = TeamResponse.model_validate(team)
    resp.member_count = len([m for m in team.members if m.left_date is None])
    return resp


@router.get("/", response_model=List[TeamResponse])
def list_teams(dept_id: Optional[int] = None, product_type: Optional[str] = None, db: Session = Depends(get_db)):
    q = (
        db.query(Team)
        .options(
            joinedload(Team.department),
            joinedload(Team.team_lead),
            joinedload(Team.members).joinedload(TeamMember.employee),
        )
        .filter(Team.is_active == True)
    )
    if dept_id:
        q = q.filter(Team.department_id == dept_id)
    if product_type:
        q = q.filter(Team.product_type == product_type)
    teams = q.order_by(Team.name).all()
    return [_enrich(t) for t in teams]


@router.get("/{team_id}", response_model=TeamResponse)
def get_team(team_id: int, db: Session = Depends(get_db)):
    team = (
        db.query(Team)
        .options(
            joinedload(Team.department),
            joinedload(Team.team_lead),
            joinedload(Team.members).joinedload(TeamMember.employee),
        )
        .filter(Team.id == team_id)
        .first()
    )
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    resp = _enrich(team)
    resp.members = [TeamMemberResponse.model_validate(m) for m in team.members]
    return resp


@router.post("/", response_model=TeamResponse, status_code=201, dependencies=[Depends(require_roles("hr"))])
def create_team(payload: TeamCreate, db: Session = Depends(get_db)):
    team = Team(**payload.model_dump())
    db.add(team)
    db.commit()
    db.refresh(team)
    return get_team(team.id, db)


@router.put("/{team_id}", response_model=TeamResponse, dependencies=[Depends(require_roles("hr"))])
def update_team(team_id: int, payload: TeamUpdate, db: Session = Depends(get_db)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(team, k, v)
    db.commit()
    return get_team(team_id, db)


@router.delete("/{team_id}", status_code=204, dependencies=[Depends(require_roles("hr"))])
def delete_team(team_id: int, db: Session = Depends(get_db)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    team.is_active = False
    db.commit()


@router.get("/{team_id}/members", response_model=List[TeamMemberResponse])
def get_members(team_id: int, db: Session = Depends(get_db)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    members = (
        db.query(TeamMember)
        .options(joinedload(TeamMember.employee))
        .filter(TeamMember.team_id == team_id, TeamMember.left_date == None)
        .all()
    )
    return [TeamMemberResponse.model_validate(m) for m in members]


@router.post("/{team_id}/members", response_model=TeamMemberResponse, status_code=201, dependencies=[Depends(require_roles("hr"))])
def add_member(team_id: int, payload: TeamMemberCreate, db: Session = Depends(get_db)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    emp = db.get(Employee, payload.employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    existing = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.employee_id == payload.employee_id,
        TeamMember.left_date == None,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee already in team")
    tm = TeamMember(team_id=team_id, **payload.model_dump())
    db.add(tm)
    db.commit()
    db.refresh(tm)
    return TeamMemberResponse.model_validate(tm)


@router.delete("/{team_id}/members/{emp_id}", status_code=204, dependencies=[Depends(require_roles("hr"))])
def remove_member(team_id: int, emp_id: int, db: Session = Depends(get_db)):
    from datetime import date
    tm = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.employee_id == emp_id,
        TeamMember.left_date == None,
    ).first()
    if not tm:
        raise HTTPException(status_code=404, detail="Member not found in team")
    tm.left_date = date.today()
    db.commit()
