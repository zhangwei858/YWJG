import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic, Progress } from 'antd';
import { WarningOutlined, BugOutlined, CheckCircleOutlined, AlertOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiHomepageQCStats, apiHomepageQCCases } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function HomepageQCDefects() {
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
    apiHomepageQCCases(currentHospitalId, page).then(ca => { setCases(ca.data); setTotal(ca.total); });
  }, [currentHospitalId, page]);

  if (loading || !stats) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const ov = stats.overall || {};
  const totalRecords = ov.total || 0;
  const totalDefects = ov.total_defects || 0;
  const defectRate = totalRecords > 0 ? Math.round((totalDefects / totalRecords) * 100) / 10 : 0;
  const gradeC = ov.grade_c || 0;
  const gradeB = ov.grade_b || 0;

  // 缺陷类型统计
  const defectMap: Record<string, number> = {};
  cases.forEach((c: any) => {
    if (c.defects) {
      c.defects.split('；').forEach((d: string) => {
        if (d.trim()) defectMap[d.trim()] = (defectMap[d.trim()] || 0) + 1;
      });
    }
  });
  const defectList = Object.entries(defectMap).map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count);

  const defectTypeOption = {
    tooltip: { trigger: 'item', formatter: '{b}: {c}次 ({d}%)' },
    legend: { type: 'scroll', bottom: 0, left: 'center', textStyle: { fontSize: 10 } },
    series: [{
      type: 'pie', radius: ['35%', '60%'], center: ['50%', '42%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: false },
      data: defectList.map((d, i) => ({ name: d.name, value: d.count, itemStyle: { color: ['#ef4444', '#f59e0b', '#f59e0b', '#5b6ef5', '#8b5cf6', '#10b981', '#14b8a6', '#ec4899'][i % 8] } })),
    }],
  };

  // 科室缺陷对比
  const deptDefectOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'value', name: '缺陷数' },
    yAxis: { type: 'category', data: (stats.deptStats || []).map((d: any) => d.dept_name), axisLabel: { fontSize: 11 } },
    series: [{
      type: 'bar', barWidth: '50%',
      data: (stats.deptStats || []).map((d: any) => ({
        value: d.defects || 0,
        itemStyle: { color: (d.defects || 0) > 10 ? '#ef4444' : (d.defects || 0) > 5 ? '#f59e0b' : '#10b981', borderRadius: [0, 4, 4, 0] },
      })),
      label: { show: true, position: 'right', fontSize: 11 },
    }],
  };

  // 质控类型评分对比
  const typeOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['质控份数', '缺陷数'], bottom: 0, textStyle: { fontSize: 11 } },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats.typeStats || []).map((t: any) => t.qc_type) },
    yAxis: [
      { type: 'value', name: '份数', position: 'left' },
      { type: 'value', name: '缺陷数', position: 'right' },
    ],
    series: [
      { name: '质控份数', type: 'bar', barWidth: '30%', data: (stats.typeStats || []).map((t: any) => t.count), itemStyle: { color: '#5b6ef5', borderRadius: [4,4,0,0] } },
      { name: '缺陷数', type: 'bar', barWidth: '30%', data: (stats.typeStats || []).map((t: any) => t.defects), itemStyle: { color: '#ef4444', borderRadius: [4,4,0,0] } },
    ],
  };

  const columns = [
    { title: '病案号', dataIndex: 'record_id', key: 'id', width: 120, render: (v: string) => <Text code style={{ fontSize: 12 }}>{v}</Text> },
    { title: '患者', dataIndex: 'patient_name', key: 'name', width: 70 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 100 },
    { title: '质控类型', dataIndex: 'qc_type', key: 'type', width: 90, render: (v: string) => <Tag>{v}</Tag> },
    { title: '评分', dataIndex: 'score', key: 'score', width: 80, render: (v: number) => <Text strong style={{ color: v >= 90 ? '#10b981' : v >= 80 ? '#f59e0b' : '#ef4444' }}>{v}</Text> },
    { title: '等级', dataIndex: 'status', key: 'status', width: 70, render: (s: string) => <Tag color={s === '甲级' ? 'green' : s === '乙级' ? 'orange' : 'red'}>{s}</Tag> },
    { title: '缺陷数', dataIndex: 'defect_count', key: 'defects', width: 70, render: (v: number) => v > 0 ? <Tag color="red">{v}</Tag> : <Tag color="green">0</Tag> },
    { title: '缺陷描述', dataIndex: 'defects', key: 'desc', width: 280, render: (v: string) => v ? <Text style={{ fontSize: 12, color: '#ef4444' }}>{v}</Text> : <Text style={{ fontSize: 12, color: '#94a3b8' }}>-</Text> },
    { title: '质控员', dataIndex: 'checker', key: 'checker', width: 80 },
    { title: '检查日期', dataIndex: 'check_date', key: 'date', width: 100 },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>总缺陷数</span>} value={totalDefects} prefix={<BugOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>平均每份 {defectRate} 个</div>
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fffbeb, #fef3c7)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>乙级病历</span>} value={gradeB} prefix={<AlertOutlined />} valueStyle={{ color: '#d97706', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>需改进</div>
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>丙级病历</span>} value={gradeC} prefix={<WarningOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>需重点整改</div>
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>无缺陷率</span>} value={totalRecords > 0 ? Math.round(((totalRecords - gradeB - gradeC) / totalRecords) * 1000) / 10 : 0} suffix="%" prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>甲级病历占比</div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={8}><ChartCard title="缺陷类型分布" option={defectTypeOption} height={320} loading={loading} /></Col>
        <Col xs={24} lg={8}><ChartCard title="各科室缺陷数对比" option={deptDefectOption} height={320} loading={loading} /></Col>
        <Col xs={24} lg={8}><ChartCard title="质控类型-份数与缺陷对比" option={typeOption} height={320} loading={loading} /></Col>
      </Row>

      {defectList.length > 0 && (
        <Card title="缺陷类型排名" className="chart-card" style={{ marginTop: 16 }}>
          {defectList.map((d, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
              <Tag color={i < 3 ? 'red' : 'orange'} style={{ minWidth: 28, textAlign: 'center' }}>{i + 1}</Tag>
              <Text style={{ flex: 1, fontSize: 13 }}>{d.name}</Text>
              <Progress percent={Math.round((d.count / Math.max(...defectList.map(x => x.count))) * 100)} size="small" style={{ width: 200 }} strokeColor={i < 3 ? '#ef4444' : '#f59e0b'} />
              <Text strong style={{ minWidth: 40 }}>{d.count}次</Text>
            </div>
          ))}
        </Card>
      )}

      <Card title="缺陷病历明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
        <Table dataSource={cases} columns={columns} rowKey="id" size="small"
          pagination={{ current: page, pageSize: 15, total, onChange: setPage, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1100 }} />
      </Card>
    </div>
  );
}
