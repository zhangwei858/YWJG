import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Tag, Progress, Table, Tree, Typography, Space, Badge, Statistic, Empty, Tooltip } from 'antd';
import {
  TrophyOutlined, CheckCircleOutlined, CloseCircleOutlined, ExclamationCircleOutlined,
  KeyOutlined, FileTextOutlined, BarChartOutlined, SafetyCertificateOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiAccreditationOverview, apiAccreditationChapters } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Title, Text, Paragraph } = Typography;

interface Indicator {
  id: number;
  indicator_code: string;
  indicator_name: string;
  category: string;
  requirement: string;
  target_value: string;
  unit: string;
  is_key: number;
  score: number;
  compliance_rate: number;
  status: string;
  evaluator: string;
  eval_date: string;
  evidence: string;
  issues: string;
}

interface Section {
  id: number;
  section_number: string;
  section_name: string;
  description: string;
  item_count: number;
  indicators: Indicator[];
}

interface Chapter {
  id: number;
  part: number;
  chapter_number: string;
  chapter_name: string;
  description: string;
  sections: Section[];
}

const statusConfig: Record<string, { color: string; icon: React.ReactNode }> = {
  '符合': { color: '#10b981', icon: <CheckCircleOutlined /> },
  '基本符合': { color: '#f59e0b', icon: <ExclamationCircleOutlined /> },
  '不符合': { color: '#ef4444', icon: <CloseCircleOutlined /> },
  '不适用': { color: '#cbd5e1', icon: <ExclamationCircleOutlined /> },
};

const gradeColors: Record<string, string> = {
  '甲等': '#dc2626',
  '乙等': '#d97706',
  '丙等': '#059669',
};

const chartColors = ['#5b6ef5', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899'];

export default function Accreditation() {
  const { currentHospitalId } = useHospitalStore();
  const [overview, setOverview] = useState<any>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [selectedSection, setSelectedSection] = useState<Section | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiAccreditationOverview(currentHospitalId),
      apiAccreditationChapters(currentHospitalId),
    ]).then(([ov, ch]) => {
      setOverview(ov);
      setChapters(ch);
      // 默认选第一个章节
      if (ch.length > 0 && ch[0].sections.length > 0) {
        setSelectedSection(ch[0].sections[0]);
      }
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  if (loading || !overview) {
    return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  }

  // 构建树形数据
  const treeData = chapters.map(chap => ({
    key: `chapter-${chap.id}`,
    title: (
      <Space size={4}>
        <Text strong style={{ fontSize: 14 }}>{chap.chapter_name}</Text>
        <Tag style={{ fontSize: 11, margin: 0 }}>{chap.part === 1 ? '前置要求' : '监测指标'}</Tag>
      </Space>
    ),
    selectable: false,
    children: chap.sections.map(sec => ({
      key: `section-${sec.id}`,
      title: (
        <Space size={4}>
          <Text style={{ fontSize: 13 }}>{sec.section_name}</Text>
          <Tag style={{ fontSize: 11, margin: 0 }}>{sec.indicators.length}项</Tag>
        </Space>
      ),
      isLeaf: true,
    })),
  }));

  const onSelect = (keys: any[], info: any) => {
    if (keys[0] && keys[0].startsWith('section-')) {
      const sectionId = Number(keys[0].replace('section-', ''));
      for (const chap of chapters) {
        const found = chap.sections.find(s => s.id === sectionId);
        if (found) { setSelectedSection(found); break; }
      }
    }
  };

  // 找到当前选中section在tree中的key
  const selectedKey = selectedSection ? `section-${selectedSection.id}` : '';

  // 图表：评审结果分布
  const statusPieOption = {
    color: ['#10b981', '#f59e0b', '#ef4444', '#cbd5e1'],
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 12, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['45%', '70%'], center: ['50%', '42%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' }, itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.1)' } },
      data: (overview.scoreStats || []).map((r: any) => ({
        name: r.status, value: r.count,
        itemStyle: {
          color: statusConfig[r.status]?.color || '#cbd5e1',
        },
      })),
    }],
  };

  // 图表：各章节符合率
  const chapterBarOption = {
    tooltip: { trigger: 'axis', formatter: (params: any) => {
      const data = params[0];
      const chap = overview.chapterStats[data.dataIndex];
      return `${chap.chapter_name}<br/>符合率: ${Math.round(chap.avg_rate * 10) / 10}%<br/>符合: ${chap.compliant} / 基本符合: ${chap.partial} / 不符合: ${chap.noncompliant}`;
    }},
    grid: { left: '3%', right: '4%', bottom: '10%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (overview.chapterStats || []).map((c: any) => c.chapter_name), axisLabel: { fontSize: 11, interval: 0, rotate: 15, color: '#64748b' }, axisLine: { lineStyle: { color: '#e2e8f0' } } },
    yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%', color: '#64748b' }, splitLine: { lineStyle: { color: '#f1f5f9' } } },
    series: [{
      type: 'bar', barWidth: '45%',
      data: (overview.chapterStats || []).map((c: any) => ({
        value: Math.round(c.avg_rate * 10) / 10,
        itemStyle: {
          color: c.avg_rate >= 90 ? { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#34d399' }, { offset: 1, color: '#10b981' }] } :
                c.avg_rate >= 80 ? { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#fbbf24' }, { offset: 1, color: '#f59e0b' }] } :
                { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#f87171' }, { offset: 1, color: '#ef4444' }] },
          borderRadius: [6, 6, 0, 0],
        },
      })),
      label: { show: true, position: 'top', formatter: '{c}%', fontSize: 11, color: '#64748b' },
    }],
  };

  // 图表：分类雷达图
  const topCategories = (overview.categoryStats || []).slice(0, 8);
  const radarOption = {
    color: ['#5b6ef5'],
    tooltip: { trigger: 'item' },
    radar: {
      indicator: topCategories.map((c: any) => ({ name: c.category, max: 100 })),
      shape: 'polygon',
      splitNumber: 4,
      axisName: { color: '#64748b', fontSize: 11 },
      splitArea: { areaStyle: { color: ['rgba(91,110,245,0.02)', 'rgba(91,110,245,0.04)', 'rgba(91,110,245,0.06)', 'rgba(91,110,245,0.08)'] } },
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: topCategories.map((c: any) => Math.round(c.avg_rate * 10) / 10),
        name: '符合率',
        areaStyle: { color: 'rgba(91, 110, 245, 0.15)' },
        lineStyle: { color: '#5b6ef5', width: 2 },
        itemStyle: { color: '#5b6ef5' },
      }],
    }],
  };

  // 指标表格列
  const indicatorColumns = [
    {
      title: '指标编码', dataIndex: 'indicator_code', key: 'code', width: 100,
      render: (code: string) => <Text code style={{ fontSize: 12 }}>{code}</Text>,
    },
    {
      title: '指标名称', dataIndex: 'indicator_name', key: 'name', width: 200,
      render: (name: string, record: Indicator) => (
        <Space size={4}>
          {record.is_key === 1 && <Tooltip title="关键指标"><KeyOutlined style={{ color: '#ec4899' }} /></Tooltip>}
          <Text strong style={{ fontSize: 13 }}>{name}</Text>
        </Space>
      ),
    },
    { title: '类别', dataIndex: 'category', key: 'category', width: 100,
      render: (cat: string) => <Tag>{cat}</Tag> },
    { title: '目标值', key: 'target', width: 120,
      render: (_: any, r: Indicator) => <Text style={{ fontSize: 12 }}>{r.target_value}{r.unit && ` ${r.unit}`}</Text> },
    { title: '评审状态', dataIndex: 'status', key: 'status', width: 100,
      render: (status: string) => {
        const cfg = statusConfig[status] || statusConfig['不适用'];
        return <Tag color={cfg.color} icon={cfg.icon}>{status}</Tag>;
      },
    },
    { title: '符合率', dataIndex: 'compliance_rate', key: 'rate', width: 120,
      render: (rate: number) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Progress percent={rate || 0} size="small" strokeColor={rate >= 90 ? '#10b981' : rate >= 70 ? '#f59e0b' : '#ef4444'} style={{ width: 70 }} />
          <span style={{ fontSize: 12, fontWeight: 600 }}>{rate || 0}%</span>
        </div>
      ),
    },
    { title: '评审员', dataIndex: 'evaluator', key: 'evaluator', width: 80 },
    { title: '评审日期', dataIndex: 'eval_date', key: 'date', width: 100,
      render: (d: string) => <Text style={{ fontSize: 12, color: '#94a3b8' }}>{d}</Text> },
    { title: '评审意见', key: 'issues', width: 200,
      render: (_: any, r: Indicator) => (
        <Tooltip title={r.evidence}>
          <Text style={{ fontSize: 12, color: r.issues ? '#ef4444' : '#94a3b8' }}>
            {r.issues || r.evidence?.substring(0, 30) + '...'}
          </Text>
        </Tooltip>
      ),
    },
  ];

  const grade = overview.grade;
  const overallRate = overview.overallRate || 0;
  const keyCompliantRate = overview.keyCompliantRate || 0;
  const excellentRate = overview.excellentRate || 0;

  return (
    <div className="page-container">
      {/* 评审等级概览 */}
      <Card bordered={false} className="accreditation-hero" style={{ marginBottom: 16, overflow: 'hidden' }}>
        <Row gutter={24} align="middle">
          <Col xs={24} sm={8} md={6}>
            <div style={{ textAlign: 'center', padding: '8px 0' }}>
              <div style={{
                width: 120, height: 120, borderRadius: '50%', margin: '0 auto',
                background: `conic-gradient(${gradeColors[grade]} ${overallRate * 3.6}deg, #f1f5f9 ${overallRate * 3.6}deg)`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                position: 'relative',
              }}>
                <div style={{
                  width: 96, height: 96, borderRadius: '50%', background: '#fff',
                  display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                }}>
                  <TrophyOutlined style={{ fontSize: 24, color: gradeColors[grade] }} />
                  <span style={{ fontSize: 28, fontWeight: 800, color: gradeColors[grade], lineHeight: 1.2 }}>{grade}</span>
                </div>
              </div>
              <div style={{ marginTop: 12 }}>
                <Text style={{ fontSize: 13, color: 'rgba(199,210,254,0.85)' }}>预判等级</Text>
              </div>
            </div>
          </Col>
          <Col xs={24} sm={16} md={18}>
            <Row gutter={[16, 16]}>
              <Col xs={12} md={6}>
                <Statistic
                  title={<span style={{ color: 'rgba(199,210,254,0.65)', fontSize: 13 }}>总体符合度</span>}
                  value={overallRate}
                  suffix="%"
                  valueStyle={{ color: '#fff', fontSize: 32, fontWeight: 700 }}
                  prefix={<SafetyCertificateOutlined />}
                />
                <div style={{ marginTop: 6 }}>
                  <Progress percent={overallRate} size="small" strokeColor="#fff" trailColor="rgba(255,255,255,0.2)" />
                </div>
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title={<span style={{ color: 'rgba(199,210,254,0.65)', fontSize: 13 }}>关键指标符合率</span>}
                  value={keyCompliantRate}
                  suffix="%"
                  valueStyle={{ color: '#fff', fontSize: 32, fontWeight: 700 }}
                  prefix={<KeyOutlined />}
                />
                <div style={{ marginTop: 6, fontSize: 12, color: 'rgba(199,210,254,0.5)' }}>
                  {overview.keyStats?.compliant || 0} 符合 / {overview.keyStats?.total || 0} 总计
                </div>
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title={<span style={{ color: 'rgba(199,210,254,0.65)', fontSize: 13 }}>优秀率</span>}
                  value={excellentRate}
                  suffix="%"
                  valueStyle={{ color: '#fff', fontSize: 32, fontWeight: 700 }}
                  prefix={<TrophyOutlined />}
                />
                <div style={{ marginTop: 6, fontSize: 12, color: 'rgba(199,210,254,0.5)' }}>
                  甲等要求 ≥20%
                </div>
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title={<span style={{ color: 'rgba(199,210,254,0.65)', fontSize: 13 }}>评审指标总数</span>}
                  value={overview.totalIndicators}
                  valueStyle={{ color: '#fff', fontSize: 32, fontWeight: 700 }}
                  prefix={<FileTextOutlined />}
                />
                <div style={{ marginTop: 6, fontSize: 12, color: 'rgba(199,210,254,0.5)' }}>
                  关键指标 {overview.keyIndicators} 项
                </div>
              </Col>
            </Row>
            <div style={{ marginTop: 16, padding: '8px 12px', background: 'rgba(129,140,248,0.12)', borderRadius: 6 }}>
              <Text style={{ color: 'rgba(199,210,254,0.75)', fontSize: 12 }}>
                评审标准：《三级医院评审标准（2025年版）云南省实施细则(试行)》 — {overview.gradeDesc}
              </Text>
            </div>
          </Col>
        </Row>
      </Card>

      {/* 图表区域 */}
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={8}>
          <ChartCard title="评审结果分布" option={statusPieOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="各章节符合率" option={chapterBarOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="专业类别符合率雷达" option={radarOption} height={300} loading={loading} />
        </Col>
      </Row>

      {/* 章节统计卡片 */}
      <Row gutter={[12, 12]} style={{ marginTop: 16 }}>
        {(overview.chapterStats || []).map((chap: any) => {
          const compliant = chap.compliant || 0;
          const partial = chap.partial || 0;
          const noncompliant = chap.noncompliant || 0;
          const total = chap.total_indicators || 1;
          const rate = Math.round((chap.avg_rate || 0) * 10) / 10;
          return (
            <Col xs={24} sm={12} lg={12} key={chap.id}>
              <Card size="small" className="chart-card" styles={{ body: { padding: 16 } }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
                  <div>
                    <Space size={6}>
                      <Text strong style={{ fontSize: 15, color: '#1e293b' }}>{chap.chapter_name}</Text>
                      {chap.part === 1 && <Tag color="red" style={{ fontSize: 11 }}>前置要求</Tag>}
                    </Space>
                    <div style={{ marginTop: 4, fontSize: 12, color: '#94a3b8' }}>
                      共 {total} 项指标 · 关键指标 {chap.key_indicators} 项
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: 28, fontWeight: 800, color: rate >= 90 ? '#10b981' : rate >= 80 ? '#f59e0b' : '#ef4444' }}>
                      {rate}%
                    </div>
                    <Text style={{ fontSize: 11, color: '#94a3b8' }}>平均符合率</Text>
                  </div>
                </div>
                <div style={{ display: 'flex', gap: 12, fontSize: 12, color: '#64748b' }}>
                  <span><Badge color="#10b981" /> 符合 <Text strong>{compliant}</Text></span>
                  <span><Badge color="#f59e0b" /> 基本符合 <Text strong>{partial}</Text></span>
                  <span><Badge color="#ef4444" /> 不符合 <Text strong>{noncompliant}</Text></span>
                </div>
                <Progress
                  percent={100}
                  size="small"
                  strokeColor={{ '0%': '#10b981', '50%': '#f59e0b', '100%': '#ef4444' }}
                  trailColor="#f1f5f9"
                  success={{ percent: (compliant / total) * 100, strokeColor: '#10b981' }}
                  style={{ marginTop: 8 }}
                />
              </Card>
            </Col>
          );
        })}
      </Row>

      {/* 指标详情：左侧树 + 右侧表格 */}
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={6}>
          <Card title="评审指标导航" className="chart-card" styles={{ body: { padding: '8px 12px' } }}>
            <Tree
              treeData={treeData}
              selectedKeys={selectedKey ? [selectedKey] : []}
              onSelect={onSelect}
              defaultExpandAll
              blockNode
            />
          </Card>
        </Col>
        <Col xs={24} lg={18}>
          <Card
            title={
              selectedSection ? (
                <Space>
                  <BarChartOutlined />
                  <span>{selectedSection.section_name}</span>
                  <Tag>{selectedSection.indicators.length} 项指标</Tag>
                </Space>
              ) : '指标详情'
            }
            className="chart-card"
            styles={{ body: { padding: 0 } }}
          >
            {selectedSection && selectedSection.indicators.length > 0 ? (
              <Table
                dataSource={selectedSection.indicators}
                columns={indicatorColumns}
                rowKey="id"
                size="small"
                pagination={false}
                scroll={{ x: 1000 }}
                expandable={{
                  expandedRowRender: (record: Indicator) => (
                    <div style={{ padding: '4px 0' }}>
                      <Paragraph style={{ marginBottom: 4 }}>
                        <Text type="secondary" style={{ fontSize: 12 }}>评审要求：</Text>
                        <Text style={{ fontSize: 12 }}>{record.requirement}</Text>
                      </Paragraph>
                      {record.evidence && (
                        <Paragraph style={{ marginBottom: 0 }}>
                          <Text type="secondary" style={{ fontSize: 12 }}>评审证据：</Text>
                          <Text style={{ fontSize: 12 }}>{record.evidence}</Text>
                        </Paragraph>
                      )}
                    </div>
                  ),
                }}
              />
            ) : (
              <Empty description="请选择左侧章节查看指标" style={{ padding: 60 }} />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}
