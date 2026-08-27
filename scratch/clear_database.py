from database.connection import SessionLocal, engine
from database.models import (
    Student, Department, Program, Venue, TimeSlot,
    ImportHistory, BackupHistory, AllocationRun, AuditLog, AppSettings
)

def clear_all_database_data():
    session = SessionLocal()
    try:
        # Delete dependent child tables first
        num_students = session.query(Student).delete()
        num_import_history = session.query(ImportHistory).delete()
        num_venues = session.query(Venue).delete()
        num_time_slots = session.query(TimeSlot).delete()
        num_departments = session.query(Department).delete()
        num_programs = session.query(Program).delete()
        num_allocation_runs = session.query(AllocationRun).delete()
        num_backup_history = session.query(BackupHistory).delete()
        num_audit_logs = session.query(AuditLog).delete()
        num_settings = session.query(AppSettings).delete()
        
        session.commit()
        
        print("Database wiped successfully!")
        print(f"Students deleted: {num_students}")
        print(f"Venues deleted (Available Seats: 0): {num_venues}")
        print(f"Time Slots deleted: {num_time_slots}")
        print(f"Departments deleted: {num_departments}")
        print(f"Programs deleted: {num_programs}")
        print(f"Import History deleted: {num_import_history}")
        print(f"Allocation Runs deleted: {num_allocation_runs}")
        print(f"Backup History deleted: {num_backup_history}")
        print(f"Audit Logs deleted: {num_audit_logs}")
        print(f"App Settings deleted: {num_settings}")

    except Exception as e:
        session.rollback()
        print(f"Error during database clear: {e}")
        raise e
    finally:
        session.close()

if __name__ == "__main__":
    clear_all_database_data()
