"""培训考试中心 Pydantic 模型。

课程管理、题库管理、考试管理、成绩统计。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# =====================================================
# 课程管理
# =====================================================
class CourseCreate(BaseModel):
    """创建课程。"""
    course_code: str = Field(..., max_length=32, description="课程编号")
    course_name: str = Field(..., max_length=256, description="课程名称")
    course_type: str = Field("在线", max_length=32, description="课程类型")
    description: Optional[str] = None
    cover_image_url: Optional[str] = Field(None, max_length=512)
    duration_minutes: int = Field(60, ge=1, description="时长(分钟)")
    difficulty_level: int = Field(1, ge=1, le=5, description="难度等级")
    max_enrollment: int = Field(200, ge=1, description="最大人数")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    pass_score: int = Field(60, ge=0, le=100, description="及格分数")
    status: int = Field(0, ge=0, le=2, description="0未开始 1进行中 2已结束")


class CourseUpdate(BaseModel):
    """更新课程。"""
    course_name: Optional[str] = Field(None, max_length=256)
    course_type: Optional[str] = Field(None, max_length=32)
    description: Optional[str] = None
    cover_image_url: Optional[str] = Field(None, max_length=512)
    duration_minutes: Optional[int] = Field(None, ge=1)
    difficulty_level: Optional[int] = Field(None, ge=1, le=5)
    max_enrollment: Optional[int] = Field(None, ge=1)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    pass_score: Optional[int] = Field(None, ge=0, le=100)
    status: Optional[int] = Field(None, ge=0, le=2)


class CourseQuery(BaseModel):
    """课程查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    course_type: Optional[str] = None
    status: Optional[int] = Field(None, ge=0, le=2)
    keyword: Optional[str] = None


# =====================================================
# 题库管理
# =====================================================
class QuestionCreate(BaseModel):
    """创建题目。"""
    question_text: str = Field(..., description="题目内容")
    question_type: int = Field(..., ge=1, le=4, description="1单选 2多选 3判断 4填空")
    option_a: Optional[str] = Field(None, max_length=512)
    option_b: Optional[str] = Field(None, max_length=512)
    option_c: Optional[str] = Field(None, max_length=512)
    option_d: Optional[str] = Field(None, max_length=512)
    correct_answer: str = Field(..., max_length=256, description="正确答案")
    explanation: Optional[str] = None
    difficulty: int = Field(1, ge=1, le=5, description="难度")
    sort_order: int = Field(0, description="排序")


class QuestionUpdate(BaseModel):
    """更新题目。"""
    question_text: Optional[str] = None
    question_type: Optional[int] = Field(None, ge=1, le=4)
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None
    difficulty: Optional[int] = Field(None, ge=1, le=5)
    sort_order: Optional[int] = None


# =====================================================
# 考试报名
# =====================================================
class EnrollmentCreate(BaseModel):
    """报名考试。"""
    course_id: int = Field(..., description="课程ID")
    physician_id: int = Field(..., description="医师ID")


# =====================================================
# 考试成绩
# =====================================================
class ExamSubmit(BaseModel):
    """提交答卷。"""
    answers: dict[str, str] = Field(..., description="答案字典 {question_id: answer}")


class ExamResult(BaseModel):
    """考试结果。"""
    exam_id: int
    score: int
    passed: bool
    total_questions: int
    correct_count: int
    submit_time: datetime


# =====================================================
# 成绩统计
# =====================================================
class ScoreQuery(BaseModel):
    """成绩查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    course_id: Optional[int] = None
    physician_id: Optional[int] = None
    passed: Optional[int] = Field(None, ge=0, le=1)
