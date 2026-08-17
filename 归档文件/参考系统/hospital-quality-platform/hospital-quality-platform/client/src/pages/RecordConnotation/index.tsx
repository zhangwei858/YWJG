import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic, Progress, Space, Tooltip } from 'antd';
import {
  ReadOutlined, TrophyOutlined, WarningOutlined, SyncOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiRecordQCStats, apiRecordQCCases } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function RecordConnotation() {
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
    apiRecordQCCases(currentHospitalId, page).then(ca => {
      setCases(ca.data);
      setTotal(ca.total);
    });
  }, [currentHospitalId, page]);

  if (loading || !stats) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const ov = stats.overall || {};
  const totalTasks = ov.total || 0;
  const excellent = ov.excellent || 0;
  const qualified = ov.qualified || 0;
  const needFix = ov.need_fix || 0;
  const avgScore = Math.round((ov.avg_score || 0) * 10) / 10;
  const totalDefects = ov.total_defects || 0;
  const excellentRate = totalTasks > 0 ? Math.round((excellent / totalTasks) * 100) : 0;

  // 维度雷达图
  const radarOption = {
    color: ['#8b5cf6'],
    tooltip: { trigger: 'item' },
    radar: {
      indicator: [
        { name: '诊断逻辑', max: 100 },
        { name: '治疗合理性', max: 100 },
        { name: '记录及时性', max: 100 },
        { name: '逻辑一致性', max: 100 },
      ],
      shape: 'polygon',
      splitNumber: 4,
      axisName: { color: '#64748b', fontSize: 12 },
      splitArea: { areaStyle: { color: ['rgba(139,92,246,0.02)', 'rgba(139,92,246,0.04)', 'rgba(139,92,246,0.06)', 'rgba(139,92,246,0.08)'] } },
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: [
          Math.round((ov.avg_diag || 0) * 10) / 10,
          Math.round((ov.avg_treat || 0) * 10) / 10,
          Math.round((ov.avg_time || 0) * 10) / 10,
          Math.round((ov.avg_logic || 0) * 10) / 10,
        ],
        name: '内涵质量',
        areaStyle: { color: 'rgba(139, 92, 246, 0.15)' },
        lineStyle: { color: '#8b5cf6', width: 2 },
        itemStyle: { color: '#8b5cf6' },
      }],
    }],
  };

  const statusOption = {
    color: ['#10b981', '#5b6ef5', '#ef4444'],
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 12, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['45%', '70%'], center: ['50%', '42%'],
      itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' }, itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.1)' } },
      data: [
        { name: '优秀', value: excellent, itemStyle: { color: '#10b981' } },
        { name: '合格', value: qualified, itemStyle: { color: '#5b6ef5' } },
        { name: '需整改', value: needFix, itemStyle: { color: '#ef4444' } },
      ],
    }],
  };

  const deptOption = {
    color: ['#5b6ef5'],
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'category', data: (stats.deptStats || []).map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
    series: [
      { name: '平均分', type: 'bar', barWidth: '50%',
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
      },
    ],
  };

  const columns = [
    { title: '患者', dataIndex: 'patient_name', key: 'name', width: 70 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 90 },
    { title: '病历类型', dataIndex: 'record_type', key: 'rtype', width: 90,
      render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '质控类型', dataIndex: 'qc_type', key: 'qtype', width: 80,
      render: (v: string) => <Tag>{v}</Tag> },
    { title: '综合评分', dataIndex: 'score', key: 'score', width: 100,
      render: (v: number) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Progress percent={v || 0} size="small" strokeColor={v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444'} style={{ width: 60 }} />
          <span style={{ fontSize: 12, fontWeight: 600 }}>{v}</span>
        </div>
      ) },
    { title: '诊断逻辑', dataIndex: 'diagnosis_logic', key: 'diag', width: 80,
      render: (v: number) => <Text style={{ color: v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444', fontWeight: 600 }}>{v}</Text> },
    { title: '治疗合理性', dataIndex: 'treatment_rationality', key: 'treat', width: 90,
      render: (v: number) => <Text style={{ color: v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444', fontWeight: 600 }}>{v}</Text> },
    { title: '记录及时性', dataIndex: 'record_timeliness', key: 'time', width: 90,
      render: (v: number) => <Text style={{ color: v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444', fontWeight: 600 }}>{v}</Text> },
    { title: '逻辑一致性', dataIndex: 'logic_consistency', key: 'logic', width: 90,
      render: (v: number) => <Text style={{ color: v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444', fontWeight: 600 }}>{v}</Text> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 70,
      render: (s: string) => <Tag color={s === '优秀' ? 'green' : s === '合格' ? 'blue' : 'red'}>{s}</Tag> },
    { title: '缺陷', dataIndex: 'defects', key: 'defects', width: 180,
      render: (v: string) => v ? <Tooltip title={v}><Text style={{ fontSize: 12, color: '#ef4444' }}>{v.substring(0, 25)}...</Text></Tooltip> : <Text style={{ fontSize: 12, color: '#94a3b8' }}>-</Text> },
    { title: '质控员', dataIndex: 'qc_person', key: 'qc', width: 70 },
    { title: '日期', dataIndex: 'qc_date', key: 'date', width: 90 },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>质控任务总数</span>} value={totalTasks}
              prefix={<ReadOutlined />} valueStyle={{ color: '#8b5cf6', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>覆盖全部科室</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>优秀率</span>} value={excellentRate} suffix="%"
              prefix={<TrophyOutlined />} valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>优秀 {excellent} · 合格 {qualified} · 需整改 {needFix}</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>平均内涵评分</span>} value={avgScore}
              prefix={<SyncOutlined />} valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>四维度加权</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>缺陷总数</span>} value={totalDefects}
              prefix={<WarningOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>需整改 {needFix} 份</div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={8}>
          <ChartCard title="内涵质量维度雷达" option={radarOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="质控结果分布" option={statusOption} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="各科室内涵评分" option={deptOption} height={300} loading={loading} />
        </Col>
      </Row>

      <Card title="病历内涵质控明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
        <Table
          dataSource={cases}
          columns={columns}
          rowKey="id"
          size="small"
          pagination={{ current: page, pageSize: 20, total, onChange: setPage, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1200 }}
        />
      </Card>
    </div>
  );
}
