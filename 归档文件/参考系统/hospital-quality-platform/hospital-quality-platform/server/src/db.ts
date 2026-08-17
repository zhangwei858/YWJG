import Database from 'better-sqlite3';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const dbPath = join(__dirname, '..', 'quality.db');
export const db = new Database(dbPath);

db.pragma('journal_mode = WAL');
db.pragma('foreign_keys = ON');

export function initDB() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS hospitals (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      level TEXT NOT NULL,
      type TEXT NOT NULL,
      bed_count INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now','localtime'))
    );

    CREATE TABLE IF NOT EXISTS departments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      name TEXT NOT NULL,
      category TEXT NOT NULL,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id)
    );

    CREATE TABLE IF NOT EXISTS core_systems (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      category TEXT NOT NULL,
      description TEXT,
      requirement TEXT
    );

    CREATE TABLE IF NOT EXISTS core_system_executions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      system_id INTEGER NOT NULL,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER,
      status TEXT NOT NULL DEFAULT '执行中',
      completion_rate REAL DEFAULT 0,
      responsible_person TEXT,
      last_check_date TEXT,
      issues TEXT,
      FOREIGN KEY (system_id) REFERENCES core_systems(id),
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    CREATE TABLE IF NOT EXISTS ward_rounds (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      round_level TEXT NOT NULL,
      doctor_name TEXT NOT NULL,
      patient_count INTEGER DEFAULT 0,
      round_date TEXT NOT NULL,
      record_quality REAL DEFAULT 100,
      issues TEXT,
      status TEXT DEFAULT '已完成',
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    CREATE TABLE IF NOT EXISTS medical_records (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      record_type TEXT NOT NULL,
      patient_name TEXT,
      score REAL DEFAULT 100,
      defect_count INTEGER DEFAULT 0,
      defects TEXT,
      checker TEXT,
      check_date TEXT NOT NULL,
      status TEXT DEFAULT '合格',
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    CREATE TABLE IF NOT EXISTS surgeries (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      surgery_name TEXT NOT NULL,
      surgery_level TEXT NOT NULL,
      surgeon TEXT NOT NULL,
      surgery_date TEXT NOT NULL,
      safety_checklist BOOLEAN DEFAULT 1,
      anesthesia_type TEXT,
      status TEXT DEFAULT '已完成',
      complications TEXT,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    CREATE TABLE IF NOT EXISTS drug_usages (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      drug_category TEXT NOT NULL,
      usage_rate REAL DEFAULT 0,
      ddd_value REAL DEFAULT 0,
      audit_count INTEGER DEFAULT 0,
      unreasonable_count INTEGER DEFAULT 0,
      record_month TEXT NOT NULL,
      status TEXT DEFAULT '正常',
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    CREATE TABLE IF NOT EXISTS indicators (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      category TEXT NOT NULL,
      unit TEXT,
      target_value REAL,
      warning_threshold REAL,
      direction TEXT NOT NULL DEFAULT '越高越好',
      description TEXT,
      source TEXT
    );

    CREATE TABLE IF NOT EXISTS indicator_records (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      indicator_id INTEGER NOT NULL,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER,
      value REAL NOT NULL,
      period TEXT NOT NULL,
      record_date TEXT NOT NULL,
      FOREIGN KEY (indicator_id) REFERENCES indicators(id),
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id)
    );

    CREATE TABLE IF NOT EXISTS alerts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER,
      indicator_id INTEGER,
      level TEXT NOT NULL DEFAULT '黄色',
      title TEXT NOT NULL,
      message TEXT,
      status TEXT NOT NULL DEFAULT '未处理',
      handler TEXT,
      created_at TEXT DEFAULT (datetime('now','localtime')),
      handled_at TEXT,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (indicator_id) REFERENCES indicators(id)
    );

    CREATE TABLE IF NOT EXISTS medical_admin_modules (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      version TEXT NOT NULL,
      module_index INTEGER NOT NULL,
      module_name TEXT NOT NULL,
      module_quote REAL DEFAULT 0,
      is_required INTEGER DEFAULT 0,
      sort_order INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS medical_admin_functions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      module_id INTEGER NOT NULL,
      function_name TEXT NOT NULL,
      sub_function_name TEXT NOT NULL,
      quote REAL DEFAULT 0,
      is_yunnan_first INTEGER DEFAULT 0,
      is_required INTEGER DEFAULT 0,
      sort_order INTEGER DEFAULT 0,
      FOREIGN KEY (module_id) REFERENCES medical_admin_modules(id)
    );

    -- ========== 医院等级评审系统 ==========
    CREATE TABLE IF NOT EXISTS accreditation_chapters (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      part INTEGER NOT NULL,
      chapter_number TEXT NOT NULL,
      chapter_name TEXT NOT NULL,
      description TEXT,
      sort_order INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS accreditation_sections (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      chapter_id INTEGER NOT NULL,
      section_number TEXT NOT NULL,
      section_name TEXT NOT NULL,
      description TEXT,
      item_count INTEGER DEFAULT 0,
      sort_order INTEGER DEFAULT 0,
      FOREIGN KEY (chapter_id) REFERENCES accreditation_chapters(id)
    );

    CREATE TABLE IF NOT EXISTS accreditation_indicators (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      section_id INTEGER NOT NULL,
      indicator_code TEXT NOT NULL,
      indicator_name TEXT NOT NULL,
      category TEXT,
      requirement TEXT,
      target_value TEXT,
      unit TEXT,
      is_key INTEGER DEFAULT 0,
      sort_order INTEGER DEFAULT 0,
      FOREIGN KEY (section_id) REFERENCES accreditation_sections(id)
    );

    CREATE TABLE IF NOT EXISTS accreditation_scores (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      indicator_id INTEGER NOT NULL,
      score REAL DEFAULT 0,
      max_score REAL DEFAULT 100,
      compliance_rate REAL DEFAULT 0,
      status TEXT DEFAULT '符合',
      evaluator TEXT,
      eval_date TEXT,
      evidence TEXT,
      issues TEXT,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (indicator_id) REFERENCES accreditation_indicators(id)
    );

    -- ========== 医务管理模块活动数据 ==========
    CREATE TABLE IF NOT EXISTS medical_admin_activities (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      module_id INTEGER NOT NULL,
      hospital_id INTEGER NOT NULL,
      activity_type TEXT NOT NULL,
      title TEXT NOT NULL,
      description TEXT,
      status TEXT DEFAULT '进行中',
      priority TEXT DEFAULT '普通',
      responsible_person TEXT,
      department TEXT,
      created_date TEXT NOT NULL,
      due_date TEXT,
      completed_date TEXT,
      metrics TEXT,
      FOREIGN KEY (module_id) REFERENCES medical_admin_modules(id),
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id)
    );

    -- ========== DRG医保支付 ==========
    CREATE TABLE IF NOT EXISTS drg_cases (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      drg_group TEXT NOT NULL,
      drg_name TEXT NOT NULL,
      case_count INTEGER DEFAULT 0,
      avg_cost REAL DEFAULT 0,
      standard_cost REAL DEFAULT 0,
      deviation_rate REAL DEFAULT 0,
      cmi REAL DEFAULT 0,
      weight REAL DEFAULT 0,
      low_risk_death INTEGER DEFAULT 0,
      record_month TEXT NOT NULL,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    -- ========== 病案首页质控 ==========
    CREATE TABLE IF NOT EXISTS homepage_qc_records (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      patient_name TEXT,
      record_id TEXT,
      score REAL DEFAULT 100,
      defect_count INTEGER DEFAULT 0,
      defects TEXT,
      qc_type TEXT,
      checker TEXT,
      check_date TEXT NOT NULL,
      status TEXT DEFAULT '合格',
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );

    -- ========== 三级公立医院绩效考核 ==========
    CREATE TABLE IF NOT EXISTS ph_assessment_indicators (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      dimension TEXT NOT NULL,
      indicator_code TEXT NOT NULL,
      indicator_name TEXT NOT NULL,
      unit TEXT,
      target_value TEXT,
      direction TEXT,
      is_national_monitor INTEGER DEFAULT 0,
      weight REAL DEFAULT 1,
      sort_order INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS ph_assessment_scores (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      indicator_id INTEGER NOT NULL,
      current_value REAL DEFAULT 0,
      score REAL DEFAULT 0,
      max_score REAL DEFAULT 100,
      national_avg REAL DEFAULT 0,
      province_avg REAL DEFAULT 0,
      rank_national INTEGER DEFAULT 0,
      rank_province INTEGER DEFAULT 0,
      trend TEXT DEFAULT '持平',
      status TEXT DEFAULT '达标',
      eval_period TEXT,
      data_source TEXT,
      remark TEXT,
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (indicator_id) REFERENCES ph_assessment_indicators(id)
    );

    -- ========== 病历内涵质控 ==========
    CREATE TABLE IF NOT EXISTS record_qc_tasks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hospital_id INTEGER NOT NULL,
      department_id INTEGER NOT NULL,
      patient_name TEXT,
      record_type TEXT,
      qc_type TEXT,
      score REAL DEFAULT 100,
      diagnosis_logic REAL DEFAULT 100,
      treatment_rationality REAL DEFAULT 100,
      record_timeliness REAL DEFAULT 100,
      logic_consistency REAL DEFAULT 100,
      defect_count INTEGER DEFAULT 0,
      defects TEXT,
      qc_person TEXT,
      qc_date TEXT NOT NULL,
      status TEXT DEFAULT '已完成',
      FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
      FOREIGN KEY (department_id) REFERENCES departments(id)
    );
  `);
}
