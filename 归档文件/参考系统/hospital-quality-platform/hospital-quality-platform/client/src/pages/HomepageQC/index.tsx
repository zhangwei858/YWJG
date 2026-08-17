import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic, Progress, Space } from 'antd';
import {
  AuditOutlined, FileDoneOutlined, WarningOutlined, CheckCircleOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiHomepageQCStats, apiHomepageQCCases } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function HomepageQC() {
  const { currentHospitalId } = useHospitalStore();
  const [stats, setStats] = useState<any>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiHomepageQCStats(currentHospitalId).then(s => setStats(s)).finally(() => setLoading(false));
  }, [currentHospitalId]);

  useEffect(() => {
    apiHomepageQCCases(currentHospitalId, page).then(ca => {
      setCases(ca.data);
      setTotal(ca.total);
    });
  }, [currentHospitalId, page]);

  if (loading || !stats) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const ov = stats.overall || {};
  const totalRecords = ov.total || 0;
  const gradeA = ov.grade_a || 0;
  const gradeB = ov.grade_b || 0;
  const gradeC = ov.grade_c || 0;
  const gradeARate = totalRecords > 0 ? Math.round((gradeA / totalRecords) * 100) : 0;
  const avgScore = Math.round((ov.avg_score || 0) * 10) / 10;
  const totalDefects = ov.total_defects || 0;

  const gradeOption = {
    color: ['#10b981', '#f59e0b', '#ef4444'],
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 12, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['45%', '70%'], center: ['50%', '42%'],
      itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' }, itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.1)' } },
      data: [
        { name: '甲级', value: gradeA, itemStyle: { color: '#10b981' } },
        { name: '乙级', value: gradeB, itemStyle: { color: '#f59e0b' } },
        { name: '丙级', value: gradeC, itemStyle: { color: '#ef4444' } },
      ],
    }],
  };

  const deptOption = {
    color: ['#5b6ef5'],
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}', color: '#64748b' }, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLine: { lineStyle: { color: '#e2e8f0' } } },
    yAxis: { type: 'category', data: (stats.deptStats || []).map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
    series: [{
      type: 'bar', barWidth: '50%',
      data: (stats.deptStats || []).map((d: any) => ({
        value: Math.round(d.avg_score * 10) / 10,
        itemStyle: {
          color: d.avg_score >= 90 ? { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#34d399' }, { offset: 1, color: '#10b981' }] } :
                d.avg_score >= 80 ? { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#fbbf24' }, { offset: 1, color: '#f59e0b' }] } :
                { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#f87171' }, { offset: 1, color: '#ef4444' }] },
          borderRadius: [0, 6, 6, 0],
        },
      })),
      label: { show: true, position: 'right', formatter: '{c}', fontSize: 11, color: '#64748b' },
    }],
  };

  const typeOption = {
    color: ['#5b6ef5', '#8b5cf6'],
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats.typeStats || []).map((t: any) => t.qc_type), axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: [
      { type: 'value', name: '份数', position: 'left', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      { type: 'value', name: '平均分', position: 'right', max: 100, splitLine: { show: false }, axisLabel: { color: '#64748b' } },
    ],
    series: [
      { name: '质控份数', type: 'bar', barWidth: '30%', data: (stats.typeStats || []).map((t: any) => t.count), itemStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#818cf8' }, { offset: 1, color: '#5b6ef5' }] }, borderRadius: [6,6,0,0] } },
      { name: '平均分', type: 'line', yAxisIndex: 1, smooth: true, data: (stats.typeStats || []).map((t: any) => Math.round(t.avg_score * 10) / 10), itemStyle: { color: '#8b5cf6' }, lineStyle: { width: 2.5 } },
    ],
  };

  const columns = [
    { title: '病案号', dataIndex: 'record_id', key: 'id', width: 120,
      render: (v: string) => <Text code style={{ fontSize: 12 }}>{v}</Text> },
    { title: '患者', dataIndex: 'patient_name', key: 'name', width: 70 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 100 },
    { title: '质控类型', dataIndex: 'qc_type', key: 'type', width: 90,
      render: (v: string) => <Tag>{v}</Tag> },
    { title: '评分', dataIndex: 'score', key: 'score', width: 100,
      render: (v: number) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 60 }} />
          <span style={{ fontSize: 12, fontWeight: 600 }}>{v}</span>
        </div>
      ) },
    { title: '等级', dataIndex: 'status', key: 'status', width: 70,
      render: (s: string) => <Tag color={s === '甲级' ? 'green' : s === '乙级' ? 'orange' : 'red'}>{s}</Tag> },
    { title: '缺陷数', dataIndex: 'defect_count', key: 'defects', width: 70,
      render: (v: number) => v > 0 ? <Tag color="red">{v}</Tag> : <Tag color="green">0</Tag> },
    { title: '缺陷描述', dataIndex: 'defects', key: 'desc', width: 200,
      render: (v: string) => v ? <Text style={{ fontSize: 12, color: '#ef4444' }}>{v}</Text> : <Text style={{ fontSize: 12, color: '#94a3b8' }}>-</Text> },
    { title: '质控员', dataIndex: 'checker', key: 'checker', width: 80 },
    { title: '检查日期', dataIndex: 'check_date', key: 'date', width: 100 },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>质控总数</span>} value={totalRecords}
              prefix={<AuditOutlined />} valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>覆盖全部科室</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>甲级率</span>} value={gradeARate} suffix="%"
              prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>甲级 {gradeA} · 乙级 {gradeB} · 丙级 {gradeC}</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>平均评分</span>} value={avgScore}
              prefix={<FileDoneOutlined />} valueStyle={{ color: '#8b5cf6', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>满分100分</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>总缺陷数</span>} value={totalDefects}
              prefix={<WarningOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>平均每份 {(totalDefects / Math.max(totalRecords, 1)).toFixed(1)} 个缺陷</div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={8}>
          <ChartCard title="首页质量等级分布" option={gradeOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="各科室平均评分" option={deptOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="质控类型分析" option={typeOption} height={300} loading={loading} />
        </Col>
      </Row>

      <Card title="首页质控明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
        <Table
          dataSource={cases}
          columns={columns}
          rowKey="id"
          size="small"
          pagination={{ current: page, pageSize: 20, total, onChange: setPage, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1000 }}
        />
      </Card>
    </div>
  );
}
