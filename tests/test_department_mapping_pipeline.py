import pytest
import openpyxl
from pathlib import Path
from database.connection import init_db, SessionLocal
from database.models import Student, Department, Program, Venue, TimeSlot
from database.repository import Repository
from engine.group_allocator import GroupAllocator
from engine.venue_optimizer import VenueOptimizer
from services.export_service import ExportService
from engine.data_importer import identify_department

@pytest.fixture(autouse=True)
def setup_test_environment():
    init_db()
    session = SessionLocal()
    session.query(Student).delete()
    session.query(Department).delete()
    session.query(Program).delete()
    session.query(Venue).delete()
    session.query(TimeSlot).delete()
    session.commit()
    session.close()

def test_identify_department_with_usn_tokens():
    """Verify that identify_department correctly maps USN branch tokens to independent departments."""
    code_ch, name_ch = identify_department("RVCE26BCH001")
    assert code_ch == "CHEM"
    assert name_ch == "Chemical Engineering"

    code_ds, name_ds = identify_department("RVCE26BCD001")
    assert code_ds == "DS"
    assert name_ds == "Data Science"

    code_cy, name_cy = identify_department("RVCE26BCY001")
    assert code_cy == "CY"
    assert name_cy == "Cyber Security"

    code_cs, name_cs = identify_department("RVCE26BCS001")
    assert code_cs == "CSE"
    assert name_cs == "Computer Science Engineering"

def test_department_immutability_through_venue_allocation_and_export(tmp_path):
    """
    Verify that student departments (CHEM, DS, CY, CSE) remain strictly independent
    and immutable across Group Allocation, Branch-wise Venue Allocation, Group-wise Venue Allocation,
    and Excel exports.
    """
    session = SessionLocal()
    try:
        # Create departments
        dept_chem = Repository.get_or_create_department(session, "Chemical Engineering", "CHEM")
        dept_ds = Repository.get_or_create_department(session, "Data Science", "DS")
        dept_cy = Repository.get_or_create_department(session, "Cyber Security", "CY")
        dept_cse = Repository.get_or_create_department(session, "Computer Science Engineering", "CSE")

        # Create program
        prog = Repository.get_or_create_program(session, "B.E 2025 SCHEME - COMPUTER SCIENCE")

        # Create sample venues and time slots
        v1 = Venue(name="Main Hall 1", capacity=100, is_active=True)
        v2 = Venue(name="Main Hall 2", capacity=100, is_active=True)
        ts1 = TimeSlot(slot_name="Slot 1", start_time="09:00 AM", end_time="10:00 AM", day_number=1)
        session.add_all([v1, v2, ts1])
        session.commit()

        # Add students with problem USNs
        students_data = [
            ("RVCE26BCH001", "Chemical Student", dept_chem.id),
            ("RVCE26BCD001", "Data Science Student", dept_ds.id),
            ("RVCE26BCY001", "Cyber Student", dept_cy.id),
            ("RVCE26BCS001", "CSE Student", dept_cse.id),
        ]

        for usn, name, d_id in students_data:
            s = Student(
                usn=usn,
                full_name=name,
                gender="Male",
                department_id=d_id,
                program_id=prog.id,
                status="Active"
            )
            session.add(s)
        session.commit()

        # Step 1: Run Group Allocation
        group_res = GroupAllocator.allocate_groups()
        assert group_res.newly_allocated_groups == 4

        # Verify DB department after group allocation
        session.expire_all()
        s_ch = session.query(Student).filter(Student.usn == "RVCE26BCH001").first()
        s_ds = session.query(Student).filter(Student.usn == "RVCE26BCD001").first()
        s_cy = session.query(Student).filter(Student.usn == "RVCE26BCY001").first()
        s_cs = session.query(Student).filter(Student.usn == "RVCE26BCS001").first()

        assert s_ch.department.name == "Chemical Engineering"
        assert s_ds.department.name == "Data Science"
        assert s_cy.department.name == "Cyber Security"
        assert s_cs.department.name == "Computer Science Engineering"

        # Step 2: Run Venue Allocation (Branch-wise)
        VenueOptimizer.optimize_allocations(mode="branch_wise", auto_backup=False)

        session.expire_all()
        s_ch = session.query(Student).filter(Student.usn == "RVCE26BCH001").first()
        s_ds = session.query(Student).filter(Student.usn == "RVCE26BCD001").first()
        s_cy = session.query(Student).filter(Student.usn == "RVCE26BCY001").first()
        assert s_ch.department.name == "Chemical Engineering"
        assert s_ds.department.name == "Data Science"
        assert s_cy.department.name == "Cyber Security"

        # Step 3: Run Venue Allocation (Group-wise)
        VenueOptimizer.optimize_allocations(mode="group_wise", auto_backup=False)

        session.expire_all()
        s_ch = session.query(Student).filter(Student.usn == "RVCE26BCH001").first()
        s_ds = session.query(Student).filter(Student.usn == "RVCE26BCD001").first()
        s_cy = session.query(Student).filter(Student.usn == "RVCE26BCY001").first()
        assert s_ch.department.name == "Chemical Engineering"
        assert s_ds.department.name == "Data Science"
        assert s_cy.department.name == "Cyber Security"

        # Step 4: Export to Excel and verify
        export_file = tmp_path / "venue_allocation_test.xlsx"
        ExportService.export_group_wise_excel(export_file)

        wb = openpyxl.load_workbook(export_file)
        ws = wb.active

        exported_rows = {}
        for row in ws.iter_rows(min_row=2, values_only=True):
            usn = row[2]
            branch = row[4]
            exported_rows[usn] = branch

        assert exported_rows["RVCE26BCH001"] == "Chemical Engineering"
        assert exported_rows["RVCE26BCD001"] == "Data Science"
        assert exported_rows["RVCE26BCY001"] == "Cyber Security"
        assert exported_rows["RVCE26BCS001"] == "Computer Science Engineering"

    finally:
        session.close()
