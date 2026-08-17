import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Space, Progress, Input, Select, Tooltip, Statistic } from 'antd';
import {
  KeyOutlined, CheckCircleOutlined, CloseCircleOutlined, ExclamationCircleOutlined,
  FileTextOutlined, SafetyCertificateOutlined, FilterOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiAccreditationChapters } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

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

interface Section { id: number; section_number: string; section_name: string; description: string; item_count: number; indicators: Indicator[]; }
interface Chapter { id: number; part: number; chapter_number: string; chapter_name: string; description: string; sections: Section[]; }

const statusConfig: Record<string, { color: string; icon: React.ReactNode }> = {
  '符合': { color: '#10b981', icon: <CheckCircleOutlined /> },
  '基本符合': { color: '#f59e0b', icon: <ExclamationCircleOutlined /> },
  '不符合': { color: '#ef4444', icon: <CloseCircleOutlined /> },
  '不适用': { color: '#cbd5e1', icon: <ExclamationCircleOutlined /> },
};

export default function AccreditationIndicators() {
  const { currentHospitalId } = useHospitalStore();
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [filterPart, setFilterPart] = useState<number | undefined>(undefined);
  const [filterStatus, setFilterStatus] = useState<string | undefined>(undefined);
  const [filterKey, setFilterKey] = useState<boolean | undefined>(undefined);

  useEffect(() => {
    setLoading(true);
    apiAccreditationChapters(currentHospitalId).then(ch => setChapters(ch)).finally(() => setLoading(false));
  }, [currentHospitalId]);

  if (loading) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  // 展开所有指标
  const allIndicators: (Indicator & { chapter_name: string; section_name: string; part: number })[] = [];
  chapters.forEach(chap => {
    chap.sections.forEach(sec => {
      sec.indicators.forEach(ind => {
        allIndicators.push({ ...ind, chapter_name: chap.chapter_name, section_name: sec.section_name, part: chap.part });
      });
    });
  });

  // 统计
  const totalIndicators = allIndicators.length;
  const keyCount = allIndicators.filter(i => i.is_key === 1).length;
  const compliant = allIndicators.filter(i => i.status === '符合').length;
  const nonCompliant = allIndicators.filter(i => i.status === '不符合').length;

  // 筛选
  let filtered = allIndicators;
  if (filterPart !== undefined) filtered = filtered.filter(i => i.part === filterPart);
  if (filterStatus) filtered = filtered.filter(i => i.status === filterStatus);
  if (filterKey !== undefined) filtered = filtered.filter(i => i.is_key === 1);
  if (searchText) filtered = filtered.filter(i =>
    i.indicator_name.includes(searchText) || i.indicator_code.includes(searchText) || i.category.includes(searchText)
  );

  // 图表：各章节指标数量
  const chapterCountOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: chapters.map(c => c.chapter_name), axisLabel: { fontSize: 10, rotate: 20 } },
    yAxis: { type: 'value', name: '指标数' },
    legend: { data: ['符合', '基本符合', '不符合'], bottom: 0, textStyle: { fontSize: 10 } },
    series: [
      { name: '符合', type: 'bar', stack: 'total', data: chapters.map(c => c.sections.reduce((s, sec) => s + sec.indicators.filter(i => i.status === '符合').length, 0)), itemStyle: { color: '#10b981' } },
      { name: '基本符合', type: 'bar', stack: 'total', data: chapters.map(c => c.sections.reduce((s, sec) => s + sec.indicators.filter(i => i.status === '基本符合').length, 0)), itemStyle: { color: '#f59e0b' } },
      { name: '不符合', type: 'bar', stack: 'total', data: chapters.map(c => c.sections.reduce((s, sec) => s + sec.indicators.filter(i => i.status === '不符合').length, 0)), itemStyle: { color: '#ef4444' } },
    ],
  };

  const columns = [
    { title: '编码', dataIndex: 'indicator_code', key: 'code', width: 90, render: (v: string) => <Text code style={{ fontSize: 11 }}>{v}</Text> },
    { title: '指标名称', dataIndex: 'indicator_name', key: 'name', width: 220,
      render: (name: string, r: any) => (
        <Space size={4}>
          {r.is_key === 1 && <Tooltip title="关键指标"><KeyOutlined style={{ color: '#ef4444' }} /></Tooltip>}
          <Text strong style={{ fontSize: 13 }}>{name}</Text>
        </Space>
      ) },
    { title: '所属章节', dataIndex: 'chapter_name', key: 'chap', width: 120, render: (v: string, r: any) => <Tooltip title={r.section_name}><Text style={{ fontSize: 12 }}>{v}</Text></Tooltip> },
    { title: '部分', dataIndex: 'part', key: 'part', width: 80, render: (v: number) => <Tag color={v === 1 ? 'red' : 'blue'}>{v === 1 ? '前置要求' : '监测指标'}</Tag> },
    { title: '类别', dataIndex: 'category', key: 'cat', width: 100, render: (v: string) => <Tag>{v}</Tag> },
    { title: '目标值', key: 'target', width: 100, render: (_: any, r: Indicator) => <Text style={{ fontSize: 12 }}>{r.target_value}{r.unit && ` ${r.unit}`}</Text> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (status: string) => { const cfg = statusConfig[status] || statusConfig['不适用']; return <Tag color={cfg.color} icon={cfg.icon}>{status}</Tag>; } },
    { title: '符合率', dataIndex: 'compliance_rate', key: 'rate', width: 110,
      render: (rate: number) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Progress percent={rate || 0} size="small" strokeColor={rate >= 90 ? '#10b981' : rate >= 70 ? '#f59e0b' : '#ef4444'} style={{ width: 60 }} />
          <span style={{ fontSize: 12, fontWeight: 600 }}>{rate || 0}%</span>
        </div>
      ) },
    { title: '评审员', dataIndex: 'evaluator', key: 'eval', width: 70 },
    { title: '评审日期', dataIndex: 'eval_date', key: 'date', width: 90, render: (d: string) => <Text style={{ fontSize: 11, color: '#94a3b8' }}>{d}</Text> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>指标总数</span>} value={totalIndicators} prefix={<FileTextOutlined />} valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fffbeb, #fef3c7)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>关键指标</span>} value={keyCount} prefix={<KeyOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>符合数</span>} value={compliant} prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>不符合数</span>} value={nonCompliant} prefix={<CloseCircleOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24}><ChartCard title="各章节指标评审结果分布" option={chapterCountOption} height={320} loading={loading} /></Col>
      </Row>

      <Card title={<Space><FilterOutlined /> 指标筛选与浏览</Space>} className="chart-card" style={{ marginTop: 16 }}
        extra={
          <Space wrap>
            <Input.Search placeholder="搜索指标名称/编码" value={searchText} onChange={e => setSearchText(e.target.value)} style={{ width: 200 }} allowClear />
            <Select placeholder="部分" value={filterPart} onChange={setFilterPart} allowClear style={{ width: 120 }}
              options={[{ value: 1, label: '前置要求' }, { value: 2, label: '监测指标' }]} />
            <Select placeholder="状态" value={filterStatus} onChange={setFilterStatus} allowClear style={{ width: 120 }}
              options={[{ value: '符合', label: '符合' }, { value: '基本符合', label: '基本符合' }, { value: '不符合', label: '不符合' }, { value: '不适用', label: '不适用' }]} />
            <Select placeholder="关键指标" value={filterKey} onChange={v => setFilterKey(v)} allowClear style={{ width: 120 }}
              options={[{ value: true, label: '仅关键指标' }]} />
          </Space>
        }
        styles={{ body: { padding: 0 } }}
      >
        <Table
          dataSource={filtered}
          columns={columns}
          rowKey="id"
          size="small"
          pagination={{ pageSize: 20, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1100 }}
          expandable={{
            expandedRowRender: (r: Indicator) => (
              <div style={{ padding: '4px 0' }}>
                <div style={{ marginBottom: 4 }}><Text type="secondary" style={{ fontSize: 12 }}>评审要求：</Text><Text style={{ fontSize: 12 }}>{r.requirement}</Text></div>
                {r.evidence && <div style={{ marginBottom: 4 }}><Text type="secondary" style={{ fontSize: 12 }}>评审证据：</Text><Text style={{ fontSize: 12 }}>{r.evidence}</Text></div>}
                {r.issues && <div><Text type="secondary" style={{ fontSize: 12 }}>存在问题：</Text><Text style={{ fontSize: 12, color: '#ef4444' }}>{r.issues}</Text></div>}
              </div>
            ),
          }}
        />
      </Card>
    </div>
  );
}
