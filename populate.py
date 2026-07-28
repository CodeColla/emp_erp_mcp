"""
DEV-ONLY seeder: fills the database (Postgres via DATABASE_URL) with synthetic
data, uploads sample document files to MinIO, and creates three dev logins
(admin/hr/emp @test.local). Never run against real HR data — real rosters come
in through `python -m api.importers.employees`.

Run from the project root:  python populate.py
Employee count (default 300):  SEED_EMPLOYEES=500 python populate.py
"""

import hashlib
import io
from decimal import Decimal
import os
import sys
import json
import random
import calendar
import uuid
from datetime import date, datetime, timedelta

# ensure project root is in path so `api` package is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import text
from api.database import engine, SessionLocal, set_current_org
from api.models import (
    Base, Office, Department, Designation, Employee, Team, TeamMember,
    SalaryStructure, PayrollRecord, PayrollRun, AttendanceRecord, LeaveType, LeaveBalance,
    LeaveApplication, Skill, EmployeeSkill, Certification, Project,
    ProjectAssignment, Asset, AssetAssignment, Document,
    EmployeeStatutoryProfile, OnboardingTemplate, OnboardingTemplateItem, User,
    Vendor, MaintenanceTicket, Organization, OrgMembership, Holiday,
)
from api.auth import hash_password
from api.crypto import blind_index
from api.services.onboarding_service import instantiate_checklist

random.seed(42)

SEED_EMPLOYEES = int(os.environ.get("SEED_EMPLOYEES", "300"))

# ---------------------------------------------------------------------------
# Name pools
# ---------------------------------------------------------------------------
MALE_FIRST = [
    "Arjun","Rahul","Vikram","Aditya","Rohan","Karthik","Suresh","Rajesh",
    "Amit","Sanjay","Deepak","Nikhil","Akash","Vivek","Pranav","Sachin",
    "Harsh","Gaurav","Ankit","Mohit","Ravi","Arun","Pradeep","Varun",
    "Siddharth","Manish","Abhishek","Kunal","Tarun","Sourav","Ritesh","Aniket",
    "Vinay","Dinesh","Sunil","Ashok","Naveen","Sushil","Hemant","Pankaj",
    "Nitin","Sameer","Sumit","Shyam","Gopal","Harish","Brijesh","Devendra",
    "Mahesh","Naresh","Lalit","Ajay","Vijay","Ramesh","Mukesh","Santosh",
    "Girish","Rakesh","Satish","Rajiv","Vinod","Sudhir","Prakash","Umesh",
    "Dhruv","Ishan","Yash","Aryan","Kabir","Parth","Neel","Rishab",
    "Wei","James","Michael","David","Daniel","William","Liam","Noah",
    "Ethan","Alexander","Benjamin","Oliver","Lucas","Mason","Logan",
]

FEMALE_FIRST = [
    "Priya","Anita","Sneha","Pooja","Kavita","Deepa","Neha","Sunita",
    "Rekha","Ritu","Meena","Geeta","Asha","Radha","Sita","Lakshmi",
    "Nisha","Swati","Ankita","Shreya","Divya","Manasi","Sonali","Pallavi",
    "Rashmi","Shweta","Smita","Archana","Bharati","Vandana","Usha","Sarita",
    "Rani","Kamla","Seema","Shilpa","Monika","Aparna","Renuka","Savita",
    "Preeti","Rohini","Kranti","Lata","Madhuri","Namita","Poonam","Sandhya",
    "Sonal","Tejal","Urmila","Vrinda","Yamini","Aarti","Bhumika","Chandrika",
    "Dhvani","Ekta","Falak","Gargi","Hema","Isha","Jahnavi","Kashish",
    "Larissa","Maria","Emma","Sofia","Isabella","Olivia","Ava","Mia",
    "Charlotte","Amelia","Harper","Evelyn","Luna","Aria","Grace",
]

LAST_NAMES = [
    "Sharma","Singh","Verma","Gupta","Kumar","Patel","Shah","Mehta",
    "Joshi","Reddy","Nair","Pillai","Iyer","Rao","Mishra","Pandey",
    "Tiwari","Dubey","Shukla","Srivastava","Agarwal","Bansal","Garg","Goyal",
    "Jain","Kapoor","Khanna","Malhotra","Arora","Bhatia","Chopra","Dhawan",
    "Gill","Grewal","Kohli","Luthra","Mehra","Nanda","Oberoi","Prasad",
    "Qadir","Rajan","Saxena","Tandon","Upadhyay","Wadhwa","Yadav","Zaveri",
    "Das","Bose","Chatterjee","Mukherjee","Ghosh","Dey","Chakraborty","Roy",
    "Menon","Krishnan","Subramaniam","Balakrishnan","Venkatesh","Narayanan",
    "Fernandez","D'Souza","Rodrigues","Pereira","Gomes","Sequeira","Lobo",
    "Tan","Lee","Lim","Ng","Chen","Wong","Goh","Kumar","Singh",
    "Smith","Johnson","Williams","Brown","Davis","Wilson","Taylor","Anderson",
]

BLOOD_GROUPS = ["A+","A-","B+","B-","O+","O-","AB+","AB-"]
MARITAL = ["Single","Married","Married","Married","Divorced"]

STATES_BY_CITY = {
    "Mumbai": ("Maharashtra","400001"),
    "Bangalore": ("Karnataka","560001"),
    "Hyderabad": ("Telangana","500001"),
    "Pune": ("Maharashtra","411001"),
    "Delhi": ("Delhi","110001"),
    "Chennai": ("Tamil Nadu","600001"),
    "Singapore": ("Singapore","018956"),
    "Sydney": ("New South Wales","2000"),
}

# CTCs in INR by level band (annual, range)
CTC_RANGE = {
    "L1":  (240000,  360000),
    "L2":  (420000,  660000),
    "L3":  (660000, 1080000),
    "L4": (1080000, 1680000),
    "L5": (1680000, 2400000),
    "L6": (2400000, 3600000),
    "L7": (3600000, 5400000),
    "L8": (5400000, 7800000),
    "L9": (7800000,12000000),
    "L10":(12000000,30000000),
}

def _scale_dist(dist: dict, target: int) -> dict:
    """Scale a {bucket: count} distribution so its counts sum to `target`,
    keeping proportions and at least 1 per bucket."""
    total = sum(dist.values())
    scaled = {k: max(1, round(v * target / total)) for k, v in dist.items()}
    keys = sorted(scaled, key=lambda k: scaled[k], reverse=True)
    i = 0
    while sum(scaled.values()) > target:
        k = keys[i % len(keys)]
        if scaled[k] > 1:
            scaled[k] -= 1
        i += 1
    i = 0
    while sum(scaled.values()) < target:
        scaled[keys[i % len(keys)]] += 1
        i += 1
    return scaled


DEPT_DIST = _scale_dist({
    "SWD":480,"HW":280,"IT":180,"SALES":160,"PROD":150,
    "FIN":140,"OPS":130,"MKT":100,"PM":100,"ADMIN":80,
    "HR":90,"TECH":70,"LEGAL":50,"EXEC":20,
}, SEED_EMPLOYEES)

OFFICE_DIST = _scale_dist({
    "Bangalore":600,"Hyderabad":400,"Pune":350,"Mumbai":300,
    "Delhi":200,"Chennai":150,"Singapore":60,"Sydney":40,
}, SEED_EMPLOYEES)

SKILL_POOL_BY_DEPT = {
    "SWD":  ["Python","JavaScript","TypeScript","React","Node.js","FastAPI","Django","Spring Boot",
              "PostgreSQL","MongoDB","Redis","Docker","Kubernetes","AWS","Machine Learning","Agile","Scrum"],
    "HW":   ["VLSI Design","PCB Design","Altium Designer","Cadence","FPGA Programming","Embedded C",
              "RTOS","Signal Processing","Circuit Analysis","SolidWorks","AutoCAD","C","C++"],
    "IT":   ["Linux","Networking (CCNA)","Cybersecurity","Active Directory","VMware","Docker",
              "AWS","Azure","Python","Office 365 Administration"],
    "FIN":  ["Financial Modelling","SAP","Python","Data Analysis","Power BI","Tableau","Excel"],
    "SALES":["Salesforce","HubSpot","Negotiation","CRM Integration Suite","Communication","Strategic Planning"],
    "MKT":  ["Digital Marketing","HubSpot","Data Analysis","Power BI","Communication"],
    "HR":   ["SAP","Communication","Leadership","Team Management","Strategic Planning"],
    "PM":   ["Project Management","Agile","Scrum","PMP","Strategic Planning","Communication"],
    "PROD": ["Six Sigma","Lean Manufacturing","ISO 9001","AutoCAD","SolidWorks","Circuit Analysis"],
    "OPS":  ["Six Sigma","Lean Manufacturing","SAP","Supply Chain","Strategic Planning","Data Analysis"],
    "LEGAL":["Corporate Law","IP Management","Communication","Negotiation"],
    "TECH": ["AWS","Azure","GCP","Microservices","Docker","Kubernetes","Machine Learning","Strategic Planning"],
    "ADMIN":["Communication","Office 365 Administration","Strategic Planning"],
    "EXEC": ["Leadership","Strategic Planning","Communication","Financial Modelling"],
}


def compute_salary(ctc_annual: float) -> dict:
    gross_monthly = round(ctc_annual / 12 * 0.82, 2)
    basic = round(gross_monthly * 0.40, 2)
    hra = round(basic * 0.50, 2)
    travel = round(min(1600, gross_monthly * 0.03), 2)
    medical = round(min(1250, gross_monthly * 0.02), 2)
    lta = round(basic / 12, 2)
    special = round(gross_monthly - basic - hra - travel - medical - lta, 2)
    pf_emp = round(min(basic * 0.12, 21600 / 12 * 0.12), 2)  # PF capped on 21600 pm basic
    pf_er = pf_emp
    prof_tax = 200.0
    annual_taxable = ctc_annual - pf_emp * 12 - prof_tax * 12
    # simple TDS slab
    if annual_taxable <= 250000:
        tds_annual = 0
    elif annual_taxable <= 500000:
        tds_annual = (annual_taxable - 250000) * 0.05
    elif annual_taxable <= 1000000:
        tds_annual = 12500 + (annual_taxable - 500000) * 0.20
    else:
        tds_annual = 112500 + (annual_taxable - 1000000) * 0.30
    tds_monthly = round(tds_annual / 12, 2)
    gratuity = round(basic / 26 * 15 / 12, 2)
    net = round(gross_monthly - pf_emp - prof_tax - tds_monthly, 2)
    return {
        "ctc_annual": round(ctc_annual, 2),
        "basic_monthly": basic,
        "hra_monthly": hra,
        "special_allowance": special,
        "travel_allowance": travel,
        "medical_allowance": medical,
        "lta_monthly": lta,
        "pf_employee": pf_emp,
        "pf_employer": pf_er,
        "professional_tax": prof_tax,
        "tds_monthly": tds_monthly,
        "gratuity_monthly": gratuity,
        "gross_monthly": gross_monthly,
        "net_monthly": net,
    }


def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def working_days_in_month(year: int, month: int) -> list:
    days = []
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        d = date(year, month, day)
        if d.weekday() < 5:  # Mon-Fri
            days.append(d)
    return days


def load_json():
    with open("populate.json") as f:
        return json.load(f)


def _bulk(db, model, rows, org_id):
    """Core bulk insert that stamps org_id (Core inserts bypass ORM events)."""
    for r in rows:
        r.setdefault("org_id", org_id)
    if rows:
        db.execute(model.__table__.insert(), rows)


def main():
    print("Dropping and recreating all tables...")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    data = load_json()
    db = SessionLocal()

    try:
        # ------------------------------------------------------------------ #
        # 0. Primary organization — set tenant context so every ORM insert
        #    below is stamped with org_id automatically. Bulk Core inserts
        #    (db.execute(insert(), rows)) bypass the event, so those rows carry
        #    org_id explicitly (ORG1 below).
        # ------------------------------------------------------------------ #
        print("Creating primary organization...")
        org1 = Organization(name="TechCorp India Pvt Ltd", legal_name="TechCorp India Private Limited",
                            gstin="29ABCDE1234F1Z5", pan="ABCDE1234F", city="Bengaluru", state="Karnataka")
        db.add(org1)
        db.flush()
        ORG1 = org1.id
        set_current_org(ORG1)

        # ------------------------------------------------------------------ #
        # 1. Offices
        # ------------------------------------------------------------------ #
        print("Inserting offices...")
        offices_map = {}  # city -> Office
        for o in data["offices"]:
            office = Office(**o)
            db.add(office)
        db.flush()
        for office in db.query(Office).all():
            offices_map[office.city] = office
        print(f"  {len(offices_map)} offices")

        # ------------------------------------------------------------------ #
        # 2. Departments
        # ------------------------------------------------------------------ #
        print("Inserting departments...")
        dept_map = {}  # code -> Department
        for d in data["departments"]:
            dept = Department(name=d["name"], code=d["code"], description=d["description"])
            db.add(dept)
        db.flush()
        for dept in db.query(Department).all():
            dept_map[dept.code] = dept
        print(f"  {len(dept_map)} departments")

        # ------------------------------------------------------------------ #
        # 3. Designations
        # ------------------------------------------------------------------ #
        print("Inserting designations...")
        desig_map = {}  # title -> Designation
        for d in data["designations"]:
            dept = dept_map.get(d["dept_code"])
            desig = Designation(
                title=d["title"],
                level_band=d["level_band"],
                department_id=dept.id if dept else None,
            )
            db.add(desig)
        db.flush()
        for desig in db.query(Designation).all():
            desig_map[desig.title] = desig
        print(f"  {len(desig_map)} designations")

        # ------------------------------------------------------------------ #
        # 4. Leave types
        # ------------------------------------------------------------------ #
        print("Inserting leave types...")
        leave_type_map = {}
        for lt in data["leave_types"]:
            obj = LeaveType(**lt)
            # Maternity/paternity are statutory block leave: every calendar day
            # counts and they cannot be taken in half days.
            if obj.code in ("ML", "PL"):
                obj.counts_calendar_days = True
                obj.half_day_allowed = False
            db.add(obj)
        db.flush()
        for lt in db.query(LeaveType).all():
            leave_type_map[lt.code] = lt
        print(f"  {len(leave_type_map)} leave types")

        # ------------------------------------------------------------------ #
        # 19a. Holiday calendar — national holidays apply org-wide; state
        #      festivals are attached to the offices in that state, which is why
        #      leave day-counts differ by location.
        # ------------------------------------------------------------------ #
        print("Creating holiday calendar...")
        NATIONAL = [
            ("2026-01-01", "New Year's Day"), ("2026-01-26", "Republic Day"),
            ("2026-03-04", "Holi"), ("2026-05-01", "May Day"),
            ("2026-08-15", "Independence Day"), ("2026-10-02", "Gandhi Jayanti"),
            ("2026-11-08", "Diwali"), ("2026-12-25", "Christmas Day"),
        ]
        # (holiday name, [office cities it applies to])
        REGIONAL = [
            ("Makar Sankranti / Pongal", "2026-01-14", ["Chennai", "Hyderabad"]),
            ("Ugadi", "2026-03-19", ["Bangalore", "Hyderabad"]),
            ("Gudi Padwa", "2026-03-19", ["Mumbai", "Pune"]),
            ("Tamil New Year", "2026-04-14", ["Chennai"]),
            ("Maharashtra Day", "2026-05-01", ["Mumbai", "Pune"]),
            ("Ganesh Chaturthi", "2026-09-14", ["Mumbai", "Pune"]),
            ("Ayudha Puja", "2026-10-19", ["Bangalore", "Chennai"]),
            ("Kannada Rajyotsava", "2026-11-01", ["Bangalore"]),
            ("Telangana Formation Day", "2026-06-02", ["Hyderabad"]),
        ]
        OPTIONAL = [
            ("2026-04-03", "Good Friday"), ("2026-03-21", "Id-ul-Fitr"),
            ("2026-10-20", "Dussehra (optional)"),
        ]
        hol_count = 0
        for iso, name in NATIONAL:
            db.add(Holiday(holiday_date=date.fromisoformat(iso), name=name, office_id=None))
            hol_count += 1
        for name, iso, cities in REGIONAL:
            for city in cities:
                office = offices_map.get(city)
                if office:
                    db.add(Holiday(holiday_date=date.fromisoformat(iso), name=name,
                                   office_id=office.id))
                    hol_count += 1
        for iso, name in OPTIONAL:
            db.add(Holiday(holiday_date=date.fromisoformat(iso), name=name,
                           office_id=None, is_optional=True))
            hol_count += 1
        db.flush()
        print(f"  {hol_count} holidays ({len(NATIONAL)} national, "
              f"{len(OPTIONAL)} optional, rest state-specific)")


        # ------------------------------------------------------------------ #
        # 5. Skills
        # ------------------------------------------------------------------ #
        print("Inserting skills...")
        skill_map = {}
        for s in data["skills"]:
            skill = Skill(**s)
            db.add(skill)
        db.flush()
        for skill in db.query(Skill).all():
            skill_map[skill.name] = skill
        print(f"  {len(skill_map)} skills")

        # ------------------------------------------------------------------ #
        # 6. Projects
        # ------------------------------------------------------------------ #
        print("Inserting projects...")
        project_list = []
        for p in data["projects"]:
            dept = dept_map.get(p["dept_code"])
            proj = Project(
                name=p["name"], code=p["code"], description=p.get("name"),
                department_id=dept.id if dept else None,
                client_name=p.get("client_name"),
                start_date=date.fromisoformat(p["start_date"]),
                end_date=date.fromisoformat(p["end_date"]) if p.get("end_date") else None,
                status=p["status"],
                project_type=p["project_type"],
                budget=p.get("budget"),
            )
            db.add(proj)
            project_list.append(proj)
        db.flush()
        print(f"  {len(project_list)} projects")

        # ------------------------------------------------------------------ #
        # 7. Generate and insert employees
        # ------------------------------------------------------------------ #
        print("Generating employees...")

        # Build (dept_code, level_band) -> [designation]
        desig_by_dept_level: dict = {}
        for desig in db.query(Designation).all():
            dept_code = None
            if desig.department:
                dept_code = desig.department.code
            key = (dept_code, desig.level_band)
            desig_by_dept_level.setdefault(key, []).append(desig)

        # Level distribution per dept (abridged; will expand proportionally)
        LEVEL_DIST = ["L3"]*27 + ["L4"]*20 + ["L2"]*13 + ["L5"]*13 + ["L6"]*10 + \
                     ["L7"]*7 + ["L8"]*5 + ["L9"]*2 + ["L1"]*3

        # Expand office list matching dist
        office_pool = []
        for city, count in OFFICE_DIST.items():
            office_pool.extend([offices_map[city]] * count)
        random.shuffle(office_pool)

        # Expand dept list matching dist
        dept_pool = []
        for code, count in DEPT_DIST.items():
            dept_pool.extend([dept_map[code]] * count)
        random.shuffle(dept_pool)

        used_emails: set = set()
        used_codes: set = set()
        employees: list[Employee] = []
        emp_by_dept: dict = {}  # dept_code -> [Employee]

        total_emp = sum(DEPT_DIST.values())  # == SEED_EMPLOYEES

        for i in range(total_emp):
            emp_code = f"EMP{i+1:04d}"
            dept = dept_pool[i]
            office = office_pool[i]

            gender = random.choice(["Male","Male","Female","Female","Male","Female","Male"])
            if gender == "Male":
                first = random.choice(MALE_FIRST)
            else:
                first = random.choice(FEMALE_FIRST)
            last = random.choice(LAST_NAMES)

            # unique email
            base_email = f"{first.lower()}.{last.lower()}"
            email = f"{base_email}@techcorp.com"
            counter = 1
            while email in used_emails:
                email = f"{base_email}{counter}@techcorp.com"
                counter += 1
            used_emails.add(email)

            personal_email = f"{first.lower()}.{last.lower()}{random.randint(1,999)}@gmail.com"

            # DOB: age 22-55
            birth_year = date.today().year - random.randint(22, 55)
            birth_month = random.randint(1, 12)
            birth_day = random.randint(1, 28)
            dob = date(birth_year, birth_month, birth_day)

            # Joining date: 1-12 years ago (except L1: 0-1 year)
            level = random.choice(LEVEL_DIST)
            if level == "L1":
                join_delta = random.randint(0, 365)
            elif level in ("L2","L3"):
                join_delta = random.randint(180, 1825)
            else:
                join_delta = random.randint(365, 3650)
            date_joined = date.today() - timedelta(days=join_delta)

            # Pick designation matching dept + level
            candidates = desig_by_dept_level.get((dept.code, level), [])
            if not candidates:
                # fallback: any designation for this level
                candidates = [d for d in desig_map.values() if d.level_band == level]
            if not candidates:
                candidates = list(desig_map.values())
            desig = random.choice(candidates)

            city = office.city
            state, pincode = STATES_BY_CITY.get(city, ("Unknown","000000"))
            nationality = "Indian" if office.country == "India" else office.country

            ctc_lo, ctc_hi = CTC_RANGE[level]
            ctc = random.randint(ctc_lo // 1000, ctc_hi // 1000) * 1000

            emp_status = random.choices(
                ["Active","Active","Active","Active","Active","On-Leave","Resigned"],
                weights=[70,10,5,5,5,3,2], k=1
            )[0]
            emp_type = random.choices(
                ["Full-Time","Full-Time","Full-Time","Contract","Part-Time","Intern"],
                weights=[60,15,10,10,3,2], k=1
            )[0]
            if level == "L1":
                emp_type = "Intern"

            emp = Employee(
                emp_code=emp_code,
                first_name=first,
                last_name=last,
                gender=gender,
                date_of_birth=dob,
                office_email=email,
                personal_email=personal_email,
                phone_personal=f"+91-{random.randint(6000000000,9999999999)}",
                phone_office=f"+91-22-{random.randint(10000000,99999999)}",
                emergency_contact_name=f"{random.choice(FEMALE_FIRST)} {last}",
                emergency_contact_phone=f"+91-{random.randint(6000000000,9999999999)}",
                emergency_contact_rel=random.choice(["Spouse","Parent","Parent","Sibling"]),
                present_address=f"{random.randint(1,999)}, {random.choice(['MG Road','Park Street','Anna Salai','Linking Road','Brigade Road'])}, {city}",
                city=city,
                state=state,
                pincode=pincode,
                nationality=nationality,
                blood_group=random.choice(BLOOD_GROUPS),
                marital_status=random.choice(MARITAL),
                department_id=dept.id,
                designation_id=desig.id,
                office_id=office.id,
                manager_id=None,
                employment_status=emp_status,
                employment_type=emp_type,
                date_joined=date_joined,
                probation_end_date=date_joined + timedelta(days=180) if emp_type != "Intern" else None,
                confirmation_date=date_joined + timedelta(days=180) if join_delta > 180 else None,
            )
            db.add(emp)
            employees.append(emp)
            emp_by_dept.setdefault(dept.code, []).append(emp)

        db.flush()
        print(f"  {len(employees)} employees inserted (pass 1)")

        # Pass 2: assign managers
        print("  Assigning managers...")
        for emp in employees:
            dept_emps = emp_by_dept.get(emp.department.code, [])
            # find employees with higher level in same dept
            senior = [
                e for e in dept_emps
                if e.id != emp.id and e.designation.level_band > emp.designation.level_band
            ]
            if senior:
                emp.manager_id = random.choice(senior[:5]).id

        db.flush()

        # Update department heads (first L9+ employee in each dept)
        print("  Setting department heads...")
        for code, dept in dept_map.items():
            seniors = [
                e for e in emp_by_dept.get(code, [])
                if e.designation.level_band in ("L9","L10")
            ]
            if not seniors:
                seniors = [
                    e for e in emp_by_dept.get(code, [])
                    if e.designation.level_band in ("L8","L7")
                ]
            if seniors:
                dept.head_id = seniors[0].id
        db.flush()

        emp_code_map = {e.emp_code: e for e in employees}
        active_emps = [e for e in employees if e.employment_status == "Active"]
        print(f"  {len(active_emps)} active employees")

        # ------------------------------------------------------------------ #
        # 8. Teams
        # ------------------------------------------------------------------ #
        print("Inserting teams...")
        team_map = {}
        for t in data["teams"]:
            dept = dept_map[t["dept_code"]]
            dept_emps = emp_by_dept.get(t["dept_code"], [])
            leads = [e for e in dept_emps if e.designation.level_band in ("L5","L6","L7")]
            lead = random.choice(leads) if leads else (dept_emps[0] if dept_emps else None)
            team = Team(
                name=t["name"], code=t["code"], description=t.get("description"),
                department_id=dept.id, product_type=t["product_type"],
                team_lead_id=lead.id if lead else None,
            )
            db.add(team)
        db.flush()
        for team in db.query(Team).all():
            team_map[team.code] = team

        # Add members: ~8-15 per team from the relevant dept
        print("  Adding team members...")
        for team in team_map.values():
            dept_emps = emp_by_dept.get(team.department.code, [])
            if not dept_emps:
                continue
            count = random.randint(8, min(15, len(dept_emps)))
            members = random.sample(dept_emps, count)
            for emp in members:
                tm = TeamMember(
                    team_id=team.id, employee_id=emp.id,
                    role="Lead" if emp.id == team.team_lead_id else random.choice(["Member","Member","Senior","Member"]),
                    joined_date=emp.date_joined + timedelta(days=random.randint(0, 90)),
                )
                db.add(tm)
        db.flush()
        print(f"  {len(team_map)} teams")

        # ------------------------------------------------------------------ #
        # 9. Salary structures
        # ------------------------------------------------------------------ #
        print("Inserting salary structures...")
        for emp in employees:
            level = emp.designation.level_band
            ctc_lo, ctc_hi = CTC_RANGE[level]
            ctc = random.randint(ctc_lo // 1000, ctc_hi // 1000) * 1000
            sal = compute_salary(ctc)
            ss = SalaryStructure(
                employee_id=emp.id,
                effective_from=emp.date_joined,
                **sal,
            )
            db.add(ss)
        db.flush()
        print(f"  {len(employees)} salary structures")

        # ------------------------------------------------------------------ #
        # 10. Payroll records (last 12 months, Active employees)
        # ------------------------------------------------------------------ #
        print("Inserting payroll records...")
        today = date.today()
        payroll_months = []
        d = today.replace(day=1)
        for _ in range(12):
            payroll_months.append((d.year, d.month))
            d = (d - timedelta(days=1)).replace(day=1)

        sal_map = {ss.employee_id: ss for ss in db.query(SalaryStructure).all()}
        payroll_records = []
        for emp in active_emps:
            ss = sal_map.get(emp.id)
            if not ss:
                continue
            # convert Decimal -> float once
            gross_m  = float(ss.gross_monthly)
            basic_m  = float(ss.basic_monthly)
            hra_m    = float(ss.hra_monthly)
            spec_m   = float(ss.special_allowance)
            travel_m = float(ss.travel_allowance)
            med_m    = float(ss.medical_allowance)
            lta_m    = float(ss.lta_monthly)
            pf_m     = float(ss.pf_employee)
            ptax_m   = float(ss.professional_tax)
            tds_m    = float(ss.tds_monthly)
            for (yr, mo) in payroll_months:
                days_in = calendar.monthrange(yr, mo)[1]
                working = len(working_days_in_month(yr, mo))
                absent = random.randint(0, 2)
                leave_d = random.randint(0, 3)
                wfh = random.randint(0, 5)
                worked = max(1, working - absent - leave_d)
                ratio = worked / working
                gross = round(gross_m * ratio, 2)
                basic = round(basic_m * ratio, 2)
                hra = round(hra_m * ratio, 2)
                special = round(spec_m * ratio, 2)
                travel = round(travel_m * ratio, 2)
                medical = round(med_m * ratio, 2)
                lta = round(lta_m * ratio, 2)
                pf_d = round(pf_m * ratio, 2)
                prof_tax = ptax_m
                tds = tds_m
                total_ded = round(pf_d + prof_tax + tds, 2)
                net = round(gross - total_ded, 2)
                status = "Paid" if (yr, mo) < (today.year, today.month) else "Pending"
                pay_date = date(yr, mo, 28) if status == "Paid" else None
                payroll_records.append({
                    "org_id": ORG1,
                    "employee_id": emp.id,
                    "payroll_month": mo,
                    "payroll_year": yr,
                    "days_in_month": days_in,
                    "days_worked": worked,
                    "days_absent": absent,
                    "days_leave": leave_d,
                    "days_wfh": wfh,
                    "basic_paid": basic,
                    "hra_paid": hra,
                    "special_allowance": special,
                    "travel_allowance": travel,
                    "medical_allowance": medical,
                    "lta_paid": lta,
                    "gross_earnings": gross,
                    "pf_deduction": pf_d,
                    "professional_tax": prof_tax,
                    "tds_deduction": tds,
                    "other_deductions": 0,
                    "total_deductions": total_ded,
                    "net_pay": net,
                    "payment_status": status,
                    "payment_date": pay_date,
                })

        _bulk(db, PayrollRecord, payroll_records, ORG1)
        db.flush()
        print(f"  {len(payroll_records)} payroll records")

        # Wrap the 3 most recent months into PayrollRun headers so the payroll
        # workspace shows a realistic run history (one Paid, one Finalized, one Draft).
        print("Creating payroll runs...")
        recent = payroll_months[:3]  # newest first
        run_statuses = ["Draft", "Finalized", "Paid"]
        for (yr, mo), status in zip(recent, run_statuses):
            recs = (
                db.query(PayrollRecord)
                .filter(PayrollRecord.payroll_year == yr, PayrollRecord.payroll_month == mo)
                .all()
            )
            if not recs:
                continue
            run = PayrollRun(
                payroll_month=mo, payroll_year=yr, status=status,
                employee_count=len(recs),
                total_gross=sum(float(r.gross_earnings) for r in recs),
                total_deductions=sum(float(r.total_deductions) for r in recs),
                total_net=sum(float(r.net_pay) for r in recs),
                finalized_at=datetime.now() if status in ("Finalized", "Paid") else None,
                paid_at=datetime.now() if status == "Paid" else None,
            )
            db.add(run)
            db.flush()
            for r in recs:
                r.run_id = run.id
                if status == "Paid":
                    r.payment_status = "Paid"
        db.flush()
        print(f"  {len(recent)} payroll runs")

        # ------------------------------------------------------------------ #
        # 11. Attendance (last 6 months)
        # ------------------------------------------------------------------ #
        print("Inserting attendance records...")
        attendance_rows = []
        att_months = payroll_months[:6]

        STATUS_WEIGHTS = ["Present"]*60 + ["WFH"]*18 + ["Present"]*5 + ["Half-Day"]*3 + ["Absent"]*4 + ["On-Leave"]*10
        CHECK_IN_TIMES = ["08:45","09:00","09:15","09:30","09:45","10:00"]
        CHECK_OUT_TIMES = ["17:30","18:00","18:30","19:00","19:30","20:00"]

        for emp in active_emps:
            for (yr, mo) in att_months:
                for d in working_days_in_month(yr, mo):
                    if d > today:
                        continue
                    st = random.choice(STATUS_WEIGHTS)
                    cin = random.choice(CHECK_IN_TIMES) if st in ("Present","WFH","Half-Day") else None
                    cout = random.choice(CHECK_OUT_TIMES) if cin else None
                    hrs = None
                    if cin and cout:
                        h_in = int(cin.split(":")[0]) + int(cin.split(":")[1])/60
                        h_out = int(cout.split(":")[0]) + int(cout.split(":")[1])/60
                        hrs = round(h_out - h_in, 2)
                        if st == "Half-Day":
                            hrs = round(hrs / 2, 2)
                    attendance_rows.append({
                        "employee_id": emp.id,
                        "attendance_date": d,
                        "status": st,
                        "check_in": cin,
                        "check_out": cout,
                        "hours_worked": hrs,
                    })

            if len(attendance_rows) > 50000:
                _bulk(db, AttendanceRecord, attendance_rows, ORG1)
                db.flush()
                attendance_rows = []

        if attendance_rows:
            _bulk(db, AttendanceRecord, attendance_rows, ORG1)
            db.flush()
        total_att = db.query(AttendanceRecord).count()
        print(f"  {total_att} attendance records")

        # ------------------------------------------------------------------ #
        # 12. Leave balances (2025, 2026)
        # ------------------------------------------------------------------ #
        # 12. Leave applications + balances (RECONCILED)
        #     Applications are generated first, then balances are derived from
        #     them, so the invariant the leave engine enforces
        #     (allocated = used + pending + available) also holds in seed data.
        #     Ranges per employee never overlap, matching the overlap rule.
        # ------------------------------------------------------------------ #
        print("Inserting leave applications + balances...")
        from api.services import leave_service as _lsvc

        REASONS = ["Personal work", "Medical appointment", "Family function", "Travel", "Rest"]
        applicable = [lt for lt in leave_type_map.values() if lt.code not in ("LOP", "ML", "PL")]
        # consumed[(emp_id, type_id, year)] = {"used": D, "pending": D}
        consumed = {}
        la_rows = []

        for emp in active_emps:
            used_ranges = []           # keep this employee's ranges disjoint
            for _ in range(random.randint(1, 3)):
                lt = random.choice(applicable)
                for _attempt in range(6):
                    start = random_date(date(2025, 1, 1), date.today() + timedelta(days=25))
                    end = start + timedelta(days=random.randint(0, 4))
                    if not any(start <= r_end and end >= r_start for r_start, r_end in used_ranges):
                        break
                else:
                    continue

                days = _lsvc.count_leave_days(db, emp, lt, start, end)
                if days <= 0:
                    continue  # range was entirely weekend/holiday

                year = start.year
                key = (emp.id, lt.id, year)
                agg = consumed.setdefault(key, {"used": Decimal(0), "pending": Decimal(0)})
                # Never let seeded consumption exceed the entitlement.
                if agg["used"] + agg["pending"] + days > Decimal(lt.days_per_year):
                    continue

                status = random.choice(["Approved", "Approved", "Approved", "Pending", "Rejected"])
                if status == "Approved":
                    agg["used"] += days
                elif status == "Pending":
                    agg["pending"] += days
                used_ranges.append((start, end))

                approver_id = emp.manager_id if status in ("Approved", "Rejected") else None
                la_rows.append({
                    "employee_id": emp.id, "leave_type_id": lt.id,
                    "start_date": start, "end_date": end, "num_days": days,
                    "reason": random.choice(REASONS), "status": status,
                    "is_half_day": False,
                    "approved_by_id": approver_id,
                    "approved_at": datetime.now() if status in ("Approved", "Rejected") else None,
                    "rejection_reason": "Team coverage during that week" if status == "Rejected" else None,
                })

        _bulk(db, LeaveApplication, la_rows, ORG1)

        lb_rows = []
        for emp in employees:
            for yr in (2025, 2026):
                for lt in leave_type_map.values():
                    if lt.code == "LOP":
                        continue  # unpaid leave is unlimited — no balance row
                    agg = consumed.get((emp.id, lt.id, yr), {"used": Decimal(0), "pending": Decimal(0)})
                    allocated = Decimal(lt.days_per_year)
                    lb_rows.append({
                        "employee_id": emp.id, "leave_type_id": lt.id, "year": yr,
                        "allocated": allocated, "used": agg["used"], "pending": agg["pending"],
                        "balance": allocated - agg["used"] - agg["pending"],
                    })
        _bulk(db, LeaveBalance, lb_rows, ORG1)
        db.flush()
        print(f"  {len(la_rows)} leave applications, {len(lb_rows)} balances (reconciled)")

        # ------------------------------------------------------------------ #
        # 14. Employee skills
        # ------------------------------------------------------------------ #
        print("Inserting employee skills...")
        es_rows = []
        seen_pairs = set()
        for emp in employees:
            pool = SKILL_POOL_BY_DEPT.get(emp.department.code, ["Communication","Problem Solving"])
            # filter to skills that exist in skill_map
            available = [s for s in pool if s in skill_map]
            if not available:
                available = list(skill_map.keys())[:5]
            num_skills = random.randint(2, min(6, len(available)))
            chosen = random.sample(available, num_skills)
            for sname in chosen:
                pair = (emp.id, skill_map[sname].id)
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                es_rows.append({
                    "employee_id": emp.id,
                    "skill_id": skill_map[sname].id,
                    "proficiency": random.choice(["Beginner","Intermediate","Intermediate","Advanced","Expert"]),
                    "years_exp": round(random.uniform(0.5, 8), 1),
                })
        _bulk(db, EmployeeSkill, es_rows, ORG1)
        db.flush()
        print(f"  {len(es_rows)} employee skills")

        # ------------------------------------------------------------------ #
        # 15. Certifications (for ~30% of employees)
        # ------------------------------------------------------------------ #
        print("Inserting certifications...")
        CERTS = [
            ("AWS Solutions Architect", "Amazon Web Services"),
            ("Azure Developer Associate", "Microsoft"),
            ("PMP", "PMI"),
            ("Scrum Master", "Scrum Alliance"),
            ("VLSI Design Professional", "IEEE"),
            ("Six Sigma Black Belt", "ASQ"),
            ("CFA Level 1", "CFA Institute"),
            ("CISSP", "ISC2"),
            ("Kubernetes Administrator", "CNCF"),
            ("Google Cloud Professional", "Google"),
        ]
        cert_rows = []
        for emp in random.sample(employees, len(employees) // 3):
            num_certs = random.randint(1, 2)
            for cert_name, org in random.sample(CERTS, num_certs):
                issue = random_date(date(2018, 1, 1), date.today() - timedelta(days=180))
                cert_rows.append({
                    "employee_id": emp.id,
                    "name": cert_name,
                    "issuing_org": org,
                    "issue_date": issue,
                    # Feb 29 + 3 years doesn't exist — fall back to Feb 28
                    "expiry_date": date(issue.year + 3, issue.month, min(issue.day, 28))
                    if issue.month == 2 and issue.day == 29
                    else date(issue.year + 3, issue.month, issue.day),
                    "is_verified": random.choice([True, False]),
                })
        _bulk(db, Certification, cert_rows, ORG1)
        db.flush()
        print(f"  {len(cert_rows)} certifications")

        # ------------------------------------------------------------------ #
        # 16. Project assignments
        # ------------------------------------------------------------------ #
        print("Inserting project assignments...")
        pa_rows = []
        proj_list = db.query(Project).all()
        seen_proj_emp = set()
        for proj in proj_list:
            dept_emps = emp_by_dept.get(proj.department.code if proj.department else "SWD", active_emps[:50])
            count = random.randint(5, min(15, len(dept_emps)))
            members = random.sample(dept_emps, count)
            roles = ["Project Manager","Lead Developer","Developer","Senior Developer","QA Engineer","Business Analyst","DevOps","Designer"]
            for idx, emp in enumerate(members):
                pair = (proj.id, emp.id)
                if pair in seen_proj_emp:
                    continue
                seen_proj_emp.add(pair)
                pa_rows.append({
                    "project_id": proj.id,
                    "employee_id": emp.id,
                    "role": roles[idx % len(roles)],
                    "allocation_pct": random.choice([50, 75, 100, 100, 100]),
                    "start_date": proj.start_date,
                    "end_date": proj.end_date,
                    "is_billable": proj.project_type == "Client",
                })
        _bulk(db, ProjectAssignment, pa_rows, ORG1)
        db.flush()
        print(f"  {len(pa_rows)} project assignments")

        # ------------------------------------------------------------------ #
        # 17. Assets
        # ------------------------------------------------------------------ #
        print("Inserting assets + assignments...")
        LAPTOP_BRANDS = [("Dell","Latitude 5520"),("HP","EliteBook 840"),("Lenovo","ThinkPad T14"),("Apple","MacBook Pro 14"),("Asus","ZenBook Pro")]
        PHONE_BRANDS  = [("Apple","iPhone 14"),("Samsung","Galaxy S22"),("OnePlus","10 Pro")]
        asset_rows = []
        aa_rows = []
        asset_counter = 1

        # Laptop for each employee
        for emp in employees:
            brand, model = random.choice(LAPTOP_BRANDS)
            acode = f"ASST{asset_counter:04d}"
            asset_counter += 1
            asset_rows.append({
                "asset_code": acode,
                "asset_type": "Laptop",
                "brand": brand,
                "model": model,
                "serial_number": f"SN{10000000 + asset_counter - 1}{random.randint(10,99)}",
                "purchase_date": emp.date_joined - timedelta(days=random.randint(0,30)),
                "warranty_till": emp.date_joined + timedelta(days=1095),
                "status": "Assigned",
            })
            aa_rows.append({
                "asset_id": asset_counter - 1,  # placeholder, updated after flush
                "employee_id": emp.id,
                "assigned_date": emp.date_joined,
                "condition_at_assign": "New",
            })

        # Access cards
        for emp in employees:
            acode = f"ASST{asset_counter:04d}"
            asset_counter += 1
            asset_rows.append({
                "asset_code": acode,
                "asset_type": "Access Card",
                "brand": "HID",
                "model": "Proximity Card",
                "serial_number": f"AC{100000 + asset_counter - 1}{random.randint(10,99)}",
                "purchase_date": emp.date_joined,
                "warranty_till": None,
                "status": "Assigned",
            })

        # Bulk insert assets
        _bulk(db, Asset, asset_rows, ORG1)
        db.flush()

        # Now do asset assignments (asset id = row index + 1 from db)
        all_assets = db.query(Asset).order_by(Asset.id).all()
        laptop_assets = [a for a in all_assets if a.asset_type == "Laptop"]
        card_assets   = [a for a in all_assets if a.asset_type == "Access Card"]

        aa_final = []
        for idx, emp in enumerate(employees):
            if idx < len(laptop_assets):
                aa_final.append({
                    "asset_id": laptop_assets[idx].id,
                    "employee_id": emp.id,
                    "assigned_date": emp.date_joined,
                    "condition_at_assign": "New",
                })
            if idx < len(card_assets):
                aa_final.append({
                    "asset_id": card_assets[idx].id,
                    "employee_id": emp.id,
                    "assigned_date": emp.date_joined,
                    "condition_at_assign": "New",
                })
        _bulk(db, AssetAssignment, aa_final, ORG1)
        db.flush()

        # Spare/unassigned pool so Facilities has assets to assign, plus a few
        # in Repair / Retired for a realistic status mix.
        spare_rows = []
        SPARE_TYPES = [("Laptop", LAPTOP_BRANDS), ("Monitor", [("Dell", "U2422H"), ("LG", "27UP550")]),
                       ("Docking Station", [("Dell", "WD19"), ("HP", "G5")]),
                       ("Headset", [("Jabra", "Evolve2"), ("Logitech", "Zone")])]
        for _ in range(70):
            atype, brands = random.choice(SPARE_TYPES)
            brand, model = random.choice(brands)
            acode = f"ASST{asset_counter:04d}"
            asset_counter += 1
            spare_rows.append({
                "asset_code": acode, "asset_type": atype, "brand": brand, "model": model,
                "serial_number": f"SP{10000000 + asset_counter}{random.randint(10, 99)}",
                "purchase_date": date.today() - timedelta(days=random.randint(30, 900)),
                "warranty_till": date.today() + timedelta(days=random.randint(30, 900)),
                "status": random.choices(["Available", "Repair", "Retired"], weights=[75, 15, 10])[0],
            })
        _bulk(db, Asset, spare_rows, ORG1)
        db.flush()
        print(f"  {len(asset_rows) + len(spare_rows)} assets, {len(aa_final)} assignments")

        # ------------------------------------------------------------------ #
        # 18. Statutory profiles (encrypted PII) for every employee
        # ------------------------------------------------------------------ #
        print("Inserting statutory profiles (encrypted)...")
        PAN_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for i, emp in enumerate(employees):
            # unique, deterministic-format synthetic identifiers
            aadhaar = f"{200000000000 + emp.id * 37:012d}"
            pan = ("".join(random.choices(PAN_CHARS, k=5))
                   + f"{1000 + emp.id:04d}"[:4] + random.choice(PAN_CHARS))
            db.add(EmployeeStatutoryProfile(
                employee_id=emp.id,
                aadhaar_number=aadhaar,
                aadhaar_last4=aadhaar[-4:],
                aadhaar_index=blind_index(aadhaar),
                pan_number=pan,
                pan_last4=pan[-4:],
                pan_index=blind_index(pan),
                bank_account_number=f"{50100000000000 + emp.id}",
                bank_account_last4=f"{50100000000000 + emp.id}"[-4:],
                bank_ifsc=random.choice(["HDFC0001234", "ICIC0004321", "SBIN0005678", "AXIS0002468"]),
                name_as_per_bank=f"{emp.first_name} {emp.last_name}",
            ))
            if i % 100 == 0:
                db.flush()
        db.flush()
        print(f"  {len(employees)} statutory profiles")

        # ------------------------------------------------------------------ #
        # 19. Document vault — real PDF files in MinIO, mixed statuses
        # ------------------------------------------------------------------ #
        print("Uploading sample documents to MinIO...")

        def make_pdf(title: str, line: str) -> bytes:
            """Tiny hand-rolled one-page PDF that browsers render fine."""
            content = f"BT /F1 18 Tf 60 720 Td ({title}) Tj 0 -30 Td /F1 11 Tf ({line}) Tj ET"
            objs = [
                "<< /Type /Catalog /Pages 2 0 R >>",
                "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
            ]
            out, offsets = "%PDF-1.4\n", []
            for n, body in enumerate(objs, start=1):
                offsets.append(len(out.encode()))
                out += f"{n} 0 obj\n{body}\nendobj\n"
            xref_at = len(out.encode())
            out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n"
            out += "".join(f"{off:010d} 00000 n \n" for off in offsets)
            out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF"
            return out.encode()

        doc_count = 0
        try:
            from api.storage import get_storage
            storage = get_storage()
            DOC_PLAN = ["aadhaar", "pan", "offer_letter", "resume"]
            REJECT_REASONS = ["Scan is blurry — please re-upload", "Wrong document uploaded", "Photo does not match records"]
            vault_emps = employees[:60]
            today = date.today()
            for i, emp in enumerate(vault_emps):
                n_docs = random.randint(2, 4)
                for doc_type in DOC_PLAN[:n_docs]:
                    # a dozen Pending for the HR queue, a few Rejected, rest Verified
                    if i < 6 and doc_type in ("aadhaar", "pan"):
                        status = "Pending"
                    elif i in (6, 7, 8) and doc_type == "resume":
                        status = "Rejected"
                    else:
                        status = "Verified"
                    pdf = make_pdf(
                        f"{doc_type.replace('_', ' ').title()} — {emp.first_name} {emp.last_name}",
                        f"Synthetic sample document for {emp.emp_code} (dev seed data)",
                    )
                    key = f"employees/{emp.id}/documents/{uuid.uuid4()}.pdf"
                    storage.put(key, io.BytesIO(pdf), "application/pdf")
                    expiry = None
                    if doc_type == "aadhaar" and i % 7 == 0:
                        # a few expiring soon → future expiry-alert demo material
                        expiry = today + timedelta(days=random.choice([20, 45, 300]))
                    db.add(Document(
                        employee_id=emp.id,
                        doc_type=doc_type,
                        status=status,
                        is_verified=status == "Verified",
                        rejection_reason=random.choice(REJECT_REASONS) if status == "Rejected" else None,
                        storage_key=key,
                        original_filename=f"{doc_type}_{emp.emp_code.lower()}.pdf",
                        mime_type="application/pdf",
                        size_bytes=len(pdf),
                        checksum_sha256=hashlib.sha256(pdf).hexdigest(),
                        expiry_date=expiry,
                        uploaded_at=datetime.combine(emp.date_joined, datetime.min.time()),
                    ))
                    doc_count += 1
            db.flush()
            print(f"  {doc_count} documents with files (first {len(vault_emps)} employees)")
        except Exception as e:
            print(f"  WARNING: MinIO unreachable ({type(e).__name__}: {e}) — skipped file-backed documents.")
            print("  Start it with: docker compose up -d minio && rerun populate.py")

        # ------------------------------------------------------------------ #
        # 19b. Facilities: vendors (with AMCs) + maintenance tickets
        # ------------------------------------------------------------------ #
        print("Creating facilities data...")
        office_objs = db.query(Office).all()
        VENDORS = [
            ("CoolAir HVAC Services", "HVAC", "Ramesh Iyer"),
            ("SparkClean Facilities", "Housekeeping", "Priya Nair"),
            ("SecureGuard Solutions", "Security", "Vikram Singh"),
            ("ByteCare IT Support", "IT", "Anjali Rao"),
            ("FreshBrew Pantry Co", "Pantry", "Suresh Menon"),
            ("BrightLite Electricals", "Electrical", "Deepak Joshi"),
        ]
        vendor_objs = []
        for i, (name, cat, contact) in enumerate(VENDORS):
            # spread AMC end dates: a couple expiring within 30 days for alerts
            amc_end = date.today() + timedelta(days=[18, 27, 120, 210, 300, 45][i])
            v = Vendor(
                name=name, category=cat, contact_person=contact,
                phone=f"98{random.randint(10000000, 99999999)}",
                email=f"contact@{name.split()[0].lower()}.in",
                amc_start=amc_end - timedelta(days=365),
                amc_end=amc_end, amc_value=random.choice([120000, 240000, 360000, 480000]),
            )
            db.add(v)
            vendor_objs.append(v)
        db.flush()

        TICKETS = [
            ("AC not cooling in Bay 3", "HVAC", "High"),
            ("Flickering lights, 2nd floor", "Electrical", "Medium"),
            ("Leaking tap in pantry", "Plumbing", "Low"),
            ("Broken chair, workstation 42", "Furniture", "Low"),
            ("Projector not working, Meeting Room A", "IT", "High"),
            ("Water cooler needs servicing", "HVAC", "Medium"),
            ("Main door access card reader faulty", "Security", "Urgent"),
            ("Restroom exhaust fan noisy", "Electrical", "Low"),
            ("Network switch overheating in server room", "IT", "Urgent"),
            ("Repaint reception wall", "Furniture", "Low"),
            ("Pantry microwave sparking", "Electrical", "High"),
            ("Parking gate barrier stuck", "Security", "Medium"),
        ]
        statuses = ["New", "New", "Assigned", "Assigned", "In Progress", "In Progress", "Resolved", "Resolved", "Closed", "New", "Assigned", "In Progress"]
        for i, (title, cat, prio) in enumerate(TICKETS):
            st = statuses[i]
            office = random.choice(office_objs)
            vendor = random.choice(vendor_objs) if st in ("Assigned", "In Progress", "Resolved", "Closed") else None
            db.add(MaintenanceTicket(
                ticket_code=f"MNT{i + 1:04d}", title=title, category=cat, priority=prio,
                status=st, office_id=office.id, vendor_id=vendor.id if vendor else None,
                cost=random.choice([1500, 3000, 8000, 15000]) if st in ("Resolved", "Closed") else None,
                due_date=date.today() + timedelta(days=random.randint(-5, 14)),
                resolved_at=datetime.now() if st in ("Resolved", "Closed") else None,
            ))
        db.flush()
        print(f"  {len(vendor_objs)} vendors, {len(TICKETS)} maintenance tickets")

        # ------------------------------------------------------------------ #
        # 20. Onboarding: default template + open checklists for recent joiners
        # ------------------------------------------------------------------ #
        print("Creating onboarding template + checklists...")
        template = OnboardingTemplate(name="Standard Joining Kit", is_default=True,
                                      description="Documents and setup steps for every new joiner")
        db.add(template)
        db.flush()
        for order, (title, doc_type, role, due) in enumerate([
            ("Upload Aadhaar card", "aadhaar", "employee", 3),
            ("Upload PAN card", "pan", "employee", 3),
            ("Upload signed offer letter", "offer_letter", "employee", 5),
            ("Upload bank proof (cancelled cheque/passbook)", "bank_proof", "employee", 7),
            ("Provision laptop and email account", None, "hr", 2),
            ("Add to payroll and PF/ESI registers", None, "hr", 10),
        ], start=1):
            db.add(OnboardingTemplateItem(
                template_id=template.id, title=title, required_doc_type=doc_type,
                assignee_role=role, due_days=due, sort_order=order,
            ))
        db.flush()

        recent_joiners = sorted(employees, key=lambda e: e.date_joined, reverse=True)[:6]
        for emp in recent_joiners:
            checklist = instantiate_checklist(db, emp, template)
            db.flush()
            # some tasks already done, so the board shows real progress
            for task in checklist.tasks:
                if random.random() < 0.4:
                    task.status = "Done"
                    task.completed_at = datetime.now()
        db.flush()
        print(f"  1 template, {len(recent_joiners)} open checklists")

        # ------------------------------------------------------------------ #
        # 21. Dev logins (NEVER seed these in a production deployment)
        # ------------------------------------------------------------------ #
        print("Creating dev users + memberships...")
        demo_emp = next((e for e in employees if e.emp_code == "EMP0042"), employees[0])
        pune_office = offices_map.get("Pune")

        def make_user(email, pw, emp_id=None):
            u = User(email=email, password_hash=hash_password(pw), role="employee",
                     roles=["employee"], employee_id=emp_id)
            db.add(u)
            db.flush()
            return u

        def add_member(user, org_id, roles, office_ids=None):
            db.add(OrgMembership(
                user_id=user.id, org_id=org_id, roles=roles,
                is_org_wide=office_ids is None, scope_office_ids=office_ids or [],
            ))

        owner = make_user("owner@test.local", "ownerpass123")     # super admin of BOTH orgs
        admin = make_user("admin@test.local", "adminpass123")
        hr = make_user("hr@test.local", "hrpass12345")
        pay = make_user("pay@test.local", "paypass12345")
        emp = make_user("emp@test.local", "emppass12345", demo_emp.id)
        hr_pune = make_user("hrpune@test.local", "punepass123")   # office-scoped demo

        add_member(owner, ORG1, ["super_admin"])
        add_member(admin, ORG1, ["super_admin"])
        add_member(hr, ORG1, ["hr", "facilities"])
        add_member(pay, ORG1, ["payroll_admin"])
        add_member(emp, ORG1, ["employee"])
        if pune_office:
            add_member(hr_pune, ORG1, ["hr"], office_ids=[pune_office.id])
        db.flush()
        print(f"  6 dev users (emp@test.local → {demo_emp.emp_code}; hrpune@ scoped to Pune)")

        # ------------------------------------------------------------------ #
        # 22. Second organization (group company) — minimal, to demo the org
        #     switcher for owner@test.local. Its data must never appear in ORG1.
        # ------------------------------------------------------------------ #
        print("Creating second organization...")
        org2 = Organization(name="Acme Labs Pvt Ltd", legal_name="Acme Labs Private Limited",
                            gstin="27AABCA5678K1Z9", pan="AABCA5678K", city="Mumbai", state="Maharashtra")
        db.add(org2)
        db.flush()
        ORG2 = org2.id
        set_current_org(ORG2)
        o2_office = Office(name="Acme Mumbai HQ", city="Mumbai", country="India")
        db.add(o2_office)
        o2_dept = Department(name="Engineering", code="ENG")
        o2_desig = Designation(title="Engineer", level_band="L4")
        db.add_all([o2_dept, o2_desig])
        db.flush()
        for i in range(12):
            g = random.choice(["Male", "Female"])
            fn = random.choice(MALE_FIRST if g == "Male" else FEMALE_FIRST)
            db.add(Employee(
                emp_code=f"ACM{i + 1:03d}", first_name=fn, last_name=random.choice(LAST_NAMES),
                gender=g, date_of_birth=date(1990, 1, 1), office_email=f"acm{i+1}@acme.in",
                date_joined=date(2024, 1, 1), department_id=o2_dept.id,
                designation_id=o2_desig.id, office_id=o2_office.id,
            ))
        db.flush()
        add_member(owner, ORG2, ["super_admin"])  # same owner, second org
        db.flush()
        set_current_org(ORG1)  # restore for the summary counts below
        print(f"  Acme Labs: 1 office, 12 employees; owner@ is super_admin of both orgs")

        # ------------------------------------------------------------------ #
        # Commit everything
        # ------------------------------------------------------------------ #
        db.commit()
        print("\n=== Database seeded successfully! ===")
        print(f"  Employees    : {db.query(Employee).count()}")
        print(f"  Departments  : {db.query(Department).count()}")
        print(f"  Teams        : {db.query(Team).count()}")
        print(f"  Offices      : {db.query(Office).count()}")
        print(f"  Payroll rows : {db.query(PayrollRecord).count()}")
        print(f"  Attendance   : {db.query(AttendanceRecord).count()}")
        print(f"  Skills       : {db.query(EmployeeSkill).count()}")
        print(f"  Projects     : {db.query(Project).count()}")
        print(f"  Assets       : {db.query(Asset).count()}")

    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    main()
