import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Statistic, Typography, Progress } from 'antd';
import { ScissorOutlined, SafetyOutlined, WarningOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiSurgeries, apiSurgeriesStats } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

const levelColors: Record<string, string> = {
  '一级手术': '#10b981', '二级手术': '#5b6ef5', '三级手术': '#f59e0b', '四级手术': '#ef4444',
};

export default function Surgeries() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<any>(null);
  const [stats, setStats] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiSurgeries(currentHospitalId, page, 15),
      apiSurgeriesStats(currentHospitalId),
    ]).then(([d, s]) => { setData(d); setStats(s); }).finally(() => setLoading(false));
  }, [currentHospitalId, page]);

  const totalSurg = (stats || []).reduce((s, r) => s + r.count, 0);
  const totalChecked = (stats || []).reduce((s, r) => s + (r.checked || 0), 0);
  const totalComp = (stats || []).reduce((s, r) => s + (r.complications || 0), 0);
  const checkRate = totalSurg > 0 ? Math.round((totalChecked / totalSurg) * 100) : 0;

  // 手术分级分布
  const levelChart = {
    tooltip: { trigger: 'item', formatter: '{b}: {c}台 ({d}%)' },
    legend: { bottom: 0, left: 'center' },
    series: [{
      type: 'pie', radius: ['35%', '60%'], center: ['50%', '45%'],
      data: (stats || []).map(s => ({
        name: s.surgery_level, value: s.count,
        itemStyle: { color: levelColors[s.surgery_level] },
      })),
      label: { formatter: '{b}\n{c}台' },
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
    }],
  };

  // 安全核查执行情况
  const safetyChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['完成核查', '未完成核查', '并发症'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats || []).map(s => s.surgery_level) },
    yAxis: { type: 'value' },
    series: [
      { name: '完成核查', type: 'bar', stack: 'total', data: (stats || []).map(s => s.checked || 0), itemStyle: { color: '#10b981' } },
      { name: '未完成核查', type: 'bar', stack: 'total', data: (stats || []).map(s => (s.count || 0) - (s.checked || 0)), itemStyle: { color: '#ef4444' } },
      { name: '并发症', type: 'line', data: (stats || []).map(s => s.complications || 0), itemStyle: { color: '#f59e0b' }, lineStyle: { width: 2 } },
    ],
  };

  const columns = [
    { title: '手术日期', dataIndex: 'surgery_date', key: 'date', width: 120 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 120 },
    { title: '手术名称', dataIndex: 'surgery_name', key: 'name', width: 130 },
    { title: '手术级别', dataIndex: 'surgery_level', key: 'level', width: 100,
      render: (l: string) => <Tag color={levelColors[l]}>{l}</Tag> },
    { title: '主刀医师', dataIndex: 'surgeon', key: 'surgeon', width: 100 },
    { title: '麻醉方式', dataIndex: 'anesthesia_type', key: 'anesthesia', width: 100,
      render: (a: string) => <Tag>{a}</Tag> },
    { title: '安全核查', dataIndex: 'safety_checklist', key: 'checklist', width: 100,
      render: (c: number) => c ? <Tag color="success" icon={<CheckCircleOutlined />}>已核查</Tag> : <Tag color="error" icon={<WarningOutlined />}>未核查</Tag> },
    { title: '并发症', dataIndex: 'complications', key: 'comp',
      render: (c: string) => c ? <Text type="danger" strong>{c}</Text> : <Text type="secondary">无</Text> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (s: string) => <Tag color="success">{s}</Tag> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="手术总量" value={totalSurg} suffix="台" prefix={<ScissorOutlined />} valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="安全核查率" value={checkRate} suffix="%" prefix={<SafetyOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title="术后并发症" value={totalComp} suffix="例" prefix={<WarningOutlined />} valueStyle={{ color: '#ef4444' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title="四级手术占比" value={Math.round(((stats || []).find(s => s.surgery_level === '四级手术')?.count || 0) / Math.max(totalSurg, 1) * 100)} suffix="%" valueStyle={{ color: '#8b5cf6' }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={10}>
          <ChartCard title="手术分级分布" option={levelChart} height={320} loading={loading} />
        </Col>
        <Col xs={24} lg={14}>
          <ChartCard title="各级手术安全核查与并发症" option={safetyChart} height={320} loading={loading} />
        </Col>
      </Row>

      <Card title="手术记录明细" style={{ marginTop: 16 }}>
        <Table
          columns={columns}
          dataSource={data?.data || []}
          rowKey="id"
          loading={loading}
          size="small"
          pagination={{
            current: page, pageSize: 15, total: data?.total || 0,
            onChange: setPage, showTotal: (t) => `共 ${t} 条`,
          }}
        />
      </Card>
    </div>
  );
}
