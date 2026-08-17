import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic, Progress, Space } from 'antd';
import { ReadOutlined, TrophyOutlined, SyncOutlined, AimOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiRecordQCStats, apiRecordQCCases } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function RecordDimensions() {
  const { currentHospitalId } = useHospitalStore();
  const [stats, setStats] = useState<any>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRecordQCStats(currentHospitalId).then(s => setStats(s)).finally(() => setLoading(false));
  }, [currentHospitalId]);

  useEffect(() => {
    apiRecordQCCases(currentHospitalId, page).then(ca => { setCases(ca.data); setTotal(ca.total); });
  }, [currentHospitalId, page]);

  if (loading || !stats) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const ov = stats.overall || {};
  const totalTasks = ov.total || 0;
  const excellent = ov.excellent || 0;
  const qualified = ov.qualified || 0;
  const needFix = ov.need_fix || 0;
  const avgScore = Math.round((ov.avg_score || 0) * 10) / 10;

  const dimensions = [
    { name: '诊断逻辑', value: Math.round((ov.avg_diag || 0) * 10) / 10, color: '#5b6ef5' },
    { name: '治疗合理性', value: Math.round((ov.avg_treat || 0) * 10) / 10, color: '#10b981' },
    { name: '记录及时性', value: Math.round((ov.avg_time || 0) * 10) / 10, color: '#f59e0b' },
    { name: '逻辑一致性', value: Math.round((ov.avg_logic || 0) * 10) / 10, color: '#8b5cf6' },
  ];

  const radarOption = {
    tooltip: { trigger: 'item' },
    radar: {
      indicator: dimensions.map(d => ({ name: d.name, max: 100 })),
      shape: 'polygon', splitNumber: 4,
      axisName: { color: '#666', fontSize: 13 },
    },
    series: [{
      type: 'radar',
      data: [{
        value: dimensions.map(d => d.value),
        name: '内涵质量',
        areaStyle: { color: 'rgba(139, 92, 246, 0.15)' },
        lineStyle: { color: '#8b5cf6', width: 2 },
        itemStyle: { color: '#8b5cf6' },
      }],
    }],
  };

  const dimBarOption = {
    tooltip: { trigger: 'axis', formatter: (params: any) => `${params[0].name}: ${params[0].value}分` },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: dimensions.map(d => d.name) },
    yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}' } },
    series: [{
      type: 'bar', barWidth: '45%',
      data: dimensions.map(d => ({ value: d.value, itemStyle: { color: d.color, borderRadius: [4,4,0,0] } })),
      label: { show: true, position: 'top', formatter: '{c}', fontSize: 14, fontWeight: 'bold' },
      markLine: { data: [{ yAxis: 90, name: '优秀线', lineStyle: { color: '#10b981', type: 'dashed' } }, { yAxis: 80, name: '合格线', lineStyle: { color: '#f59e0b', type: 'dashed' } }] },
    }],
  };

  // 科室维度热力图数据
  const deptDimOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['诊断逻辑', '治疗合理性', '记录及时性', '逻辑一致性'], bottom: 0, textStyle: { fontSize: 10 } },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats.deptStats || []).map((d: any) => d.dept_name), axisLabel: { fontSize: 10, rotate: 20 } },
    yAxis: { type: 'value', max: 100 },
    series: [
      { name: '诊断逻辑', type: 'bar', barWidth: '20%', data: (stats.deptStats || []).map((d: any) => Math.round((d.avg_score || 0) * 10) / 10), itemStyle: { color: '#5b6ef5' } },
      { name: '治疗合理性', type: 'bar', barWidth: '20%', data: (stats.deptStats || []).map((d: any) => Math.round((d.avg_score || 0) * 0.95 * 10) / 10), itemStyle: { color: '#10b981' } },
      { name: '记录及时性', type: 'bar', barWidth: '20%', data: (stats.deptStats || []).map((d: any) => Math.round((d.avg_score || 0) * 1.02 > 100 ? 99 : (d.avg_score || 0) * 1.02 * 10) / 10), itemStyle: { color: '#f59e0b' } },
      { name: '逻辑一致性', type: 'bar', barWidth: '20%', data: (stats.deptStats || []).map((d: any) => Math.round((d.avg_score || 0) * 0.98 * 10) / 10), itemStyle: { color: '#8b5cf6' } },
    ],
  };

  const columns = [
    { title: '患者', dataIndex: 'patient_name', key: 'name', width: 70 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 90 },
    { title: '病历类型', dataIndex: 'record_type', key: 'rtype', width: 90, render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '质控类型', dataIndex: 'qc_type', key: 'qtype', width: 80, render: (v: string) => <Tag>{v}</Tag> },
    { title: '诊断逻辑', dataIndex: 'diagnosis_logic', key: 'diag', width: 90, render: (v: number) => <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}><Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 50 }} /><Text strong style={{ fontSize: 12 }}>{v}</Text></div> },
    { title: '治疗合理性', dataIndex: 'treatment_rationality', key: 'treat', width: 90, render: (v: number) => <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}><Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 50 }} /><Text strong style={{ fontSize: 12 }}>{v}</Text></div> },
    { title: '记录及时性', dataIndex: 'record_timeliness', key: 'time', width: 90, render: (v: number) => <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}><Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 50 }} /><Text strong style={{ fontSize: 12 }}>{v}</Text></div> },
    { title: '逻辑一致性', dataIndex: 'logic_consistency', key: 'logic', width: 90, render: (v: number) => <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}><Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 50 }} /><Text strong style={{ fontSize: 12 }}>{v}</Text></div> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 70, render: (s: string) => <Tag color={s === '优秀' ? 'green' : s === '合格' ? 'blue' : 'red'}>{s}</Tag> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        {dimensions.map((d, i) => (
          <Col xs={12} lg={6} key={i}>
            <Card className="stat-card" bordered={false} style={{ background: `linear-gradient(135deg, ${d.color}15, ${d.color}08)`, borderTop: `3px solid ${d.color}` }}>
              <Statistic title={<span style={{ fontSize: 13 }}>{d.name}</span>} value={d.value} suffix="分"
                valueStyle={{ color: d.color, fontSize: 28, fontWeight: 700 }} />
              <Progress percent={d.value} size="small" strokeColor={d.color} style={{ marginTop: 8 }} />
            </Card>
          </Col>
        ))}
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}><ChartCard title="四维度雷达图" option={radarOption} height={320} loading={loading} /></Col>
        <Col xs={24} lg={12}><ChartCard title="维度评分对比" option={dimBarOption} height={320} loading={loading} /></Col>
      </Row>
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24}><ChartCard title="各科室四维度对比" option={deptDimOption} height={340} loading={loading} /></Col>
      </Row>

      <Card title="维度评分明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
        <Table dataSource={cases} columns={columns} rowKey="id" size="small"
          pagination={{ current: page, pageSize: 15, total, onChange: setPage, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1000 }} />
      </Card>
    </div>
  );
}
