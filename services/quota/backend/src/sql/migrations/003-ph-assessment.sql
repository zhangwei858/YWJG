-- 三级公立医院绩效考核表结构
-- 来源：hospital-quality-platform/ph-assessment
-- 适配：quota 服务（PostgreSQL，无 hospital_id 单院模式）

CREATE TABLE IF NOT EXISTS ph_assessment_indicators (
  id            SERIAL PRIMARY KEY,
  dimension     TEXT NOT NULL,
  indicator_code TEXT NOT NULL,
  indicator_name TEXT NOT NULL,
  unit          TEXT,
  target_value  TEXT,
  direction     TEXT,
  is_national_monitor INTEGER DEFAULT 0,
  weight        REAL DEFAULT 1,
  sort_order    INTEGER DEFAULT 0,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ph_assessment_scores (
  id             SERIAL PRIMARY KEY,
  indicator_id   INTEGER NOT NULL REFERENCES ph_assessment_indicators(id) ON DELETE CASCADE,
  current_value  REAL DEFAULT 0,
  score          REAL DEFAULT 0,
  max_score      REAL DEFAULT 100,
  national_avg   REAL DEFAULT 0,
  province_avg   REAL DEFAULT 0,
  rank_national  INTEGER DEFAULT 0,
  rank_province  INTEGER DEFAULT 0,
  trend          TEXT DEFAULT '持平',
  status         TEXT DEFAULT '达标',
  eval_period    TEXT,
  data_source    TEXT,
  remark         TEXT,
  created_at     TIMESTAMPTZ DEFAULT NOW(),
  updated_at     TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ph_assessment_scores_indicator ON ph_assessment_scores(indicator_id);
CREATE INDEX IF NOT EXISTS idx_ph_assessment_indicators_dim ON ph_assessment_indicators(dimension);
