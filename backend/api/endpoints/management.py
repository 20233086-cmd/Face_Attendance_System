from datetime import date, datetime
from io import BytesIO
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import and_
from backend.core.database import get_db
from backend.db.models import Class, Student, StudentClass, Course, Schedule, AttendanceLog, AttendanceSession

router = APIRouter(prefix='/management', tags=['Management'])

class CourseIn(BaseModel):
    code: str
    name: str
    description: Optional[str] = ''

class ScheduleIn(BaseModel):
    class_id: int
    course_id: int
    weekday: int
    schedule_date: date
    start_time: str
    end_time: str
    room: str = ''

@router.get('/courses')
def courses(db: Session = Depends(get_db)):
    return [{'id':x.id,'code':x.code,'name':x.name,'description':x.description} for x in db.query(Course).order_by(Course.name).all()]

@router.post('/courses')
def add_course(p: CourseIn, db: Session = Depends(get_db)):
    x=Course(code=p.code.strip(), name=p.name.strip(), description=p.description)
    db.add(x); db.commit(); db.refresh(x); return x

@router.get('/schedules')
def schedules(from_date: Optional[date]=None, to_date: Optional[date]=None, class_id: Optional[int]=None, db: Session=Depends(get_db)):
    q=db.query(Schedule, Course, Class).join(Course, Schedule.course_id==Course.id).join(Class, Schedule.class_id==Class.id)
    if from_date: q=q.filter(Schedule.schedule_date>=from_date)
    if to_date: q=q.filter(Schedule.schedule_date<=to_date)
    if class_id: q=q.filter(Schedule.class_id==class_id)
    return [{'id':s.id,'course_id':c.id,'course_code':c.code,'course_name':c.name,'class_id':cl.id,'class_name':cl.class_name,'weekday':s.weekday,'date':s.schedule_date.isoformat(),'start_time':s.start_time,'end_time':s.end_time,'room':s.room} for s,c,cl in q.order_by(Schedule.schedule_date,Schedule.start_time).all()]

@router.post('/schedules')
def add_schedule(p: ScheduleIn, db: Session=Depends(get_db)):
    x=Schedule(**p.model_dump()); db.add(x); db.commit(); db.refresh(x); return {'id':x.id,'message':'Đã thêm lịch học'}

@router.get('/attendance/history')
def history(class_id: Optional[int]=None, from_date: Optional[date]=None, to_date: Optional[date]=None, db: Session=Depends(get_db)):
    q=db.query(AttendanceLog, Student, AttendanceSession).join(Student).join(AttendanceSession)
    if class_id: q=q.filter(AttendanceSession.class_id==class_id)
    if from_date: q=q.filter(AttendanceSession.session_date>=from_date)
    if to_date: q=q.filter(AttendanceSession.session_date<=to_date)
    return [{'student_code':st.student_code,'name':st.full_name,'date':se.session_date.isoformat(),'time':log.checkin_time.isoformat() if log.checkin_time else '', 'status':getattr(log.status,'value',str(log.status)),'confidence':log.confidence_score} for log,st,se in q.order_by(AttendanceSession.session_date.desc(),AttendanceLog.checkin_time.desc()).all()]

@router.get('/attendance/export.xlsx')
def export_excel(class_id: Optional[int]=None, from_date: Optional[date]=None, to_date: Optional[date]=None, db: Session=Depends(get_db)):
    try:
        from openpyxl import Workbook
    except ImportError: raise HTTPException(500,'Thiếu openpyxl. Chạy pip install openpyxl')
    rows=history(class_id,from_date,to_date,db)
    wb=Workbook(); ws=wb.active; ws.title='Diem danh'
    ws.append(['Mã SV','Họ tên','Ngày','Thời gian','Trạng thái','Độ tương đồng'])
    for r in rows: ws.append([r['student_code'],r['name'],r['date'],r['time'],r['status'],r['confidence']])
    for col in ws.columns: ws.column_dimensions[col[0].column_letter].width=22
    out=BytesIO(); wb.save(out); out.seek(0)
    return StreamingResponse(out, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition':'attachment; filename=attendance_report.xlsx'})

@router.get('/courses/{course_id}')
def course_detail(course_id: int, db: Session = Depends(get_db)):
    x = db.query(Course).filter(Course.id == course_id).first()
    if not x:
        raise HTTPException(404, 'Không tìm thấy môn học')
    schedules = db.query(Schedule).filter(Schedule.course_id == course_id).order_by(Schedule.schedule_date, Schedule.start_time).all()
    return {'id': x.id, 'code': x.code, 'name': x.name, 'description': x.description or '', 'schedules': [
        {'id': s.id, 'class_id': s.class_id, 'weekday': s.weekday, 'date': s.schedule_date.isoformat(), 'start_time': s.start_time, 'end_time': s.end_time, 'room': s.room or ''}
        for s in schedules
    ]}

@router.delete('/courses/{course_id}')
def delete_course(course_id: int, db: Session = Depends(get_db)):
    x = db.query(Course).filter(Course.id == course_id).first()
    if not x: raise HTTPException(404, 'Không tìm thấy môn học')
    db.delete(x); db.commit(); return {'message': 'Đã xóa môn học'}

@router.delete('/schedules/{schedule_id}')
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    x = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if not x: raise HTTPException(404, 'Không tìm thấy lịch học')
    db.delete(x); db.commit(); return {'message': 'Đã xóa lịch học'}

@router.get('/upcoming')
def upcoming(limit: int = 10, db: Session = Depends(get_db)):
    today = date.today()
    q = db.query(Schedule, Course, Class).join(Course, Schedule.course_id == Course.id).join(Class, Schedule.class_id == Class.id).filter(Schedule.schedule_date >= today)
    return [{'id': s.id, 'date': s.schedule_date.isoformat(), 'weekday': s.weekday, 'start_time': s.start_time, 'end_time': s.end_time, 'room': s.room or '', 'course_code': c.code, 'course_name': c.name, 'class_name': cl.class_name} for s,c,cl in q.order_by(Schedule.schedule_date, Schedule.start_time).limit(max(1,min(limit,100))).all()]
