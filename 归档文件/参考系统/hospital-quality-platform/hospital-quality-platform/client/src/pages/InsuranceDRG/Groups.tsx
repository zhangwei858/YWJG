import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic } from 'antd';
import { PieChartOutlined, BarChartOutlined, DollarOutlined, RiseOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiDrgStats, apiDrgDepartment } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function DRGGroups() {
  const { currentHospitalId } = useHospitalStore();
  const [stats, setStats] = useState<any[]>([]);
  const [deptData, setDeptData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiDrgStats(currentHospitalId),
      apiDrgDepartment(currentHospitalId),
    ]).then(([st, dept]) => {
      setStats(st);
      setDeptData(dept);
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  if (loading) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const totalCases = stats.reduce((s, r) => s + r.total_cases, 0);
  const totalCost = stats.reduce((s, r) => s + r.avg_cost * r.total_cases, 0);
  const avgCMI = stats.length > 0 ? stats.reduce((s, r) => s + r.avg_cmi * r.total_cases, 0) / totalCases : 0;
  const highDeviation = stats.filter((r: any) => r.avg_deviation > 10).length;

  const costDistOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: stats.map((s: any) => s.drg_group), axisLabel: { fontSize: 11, rotate: 30 } },
    yAxis: [
      { type: 'value', name: '次均费用(元)', position: 'left' },
      { type: 'value', name: '标准费用(元)', position: 'right' },
    ],
    legend: { data: ['次均费用', '标准费用'], bottom: 0, textStyle: { fontSize: 11 } },
    series: [
      { name: '次均费用', type: 'bar', barWidth: '35%', data: stats.map((s: any) => Math.round(s.avg_cost)), itemStyle: { color: '#5b6ef5', borderRadius: [4,4,0,0] } },
      { name: '标准费用', type: 'bar', barWidth: '35%', data: stats.map((s: any) => Math.round(s.avg_std_cost)), itemStyle: { color: '#10b981', borderRadius: [4,4,0,0] } },
    ],
  };

  const deviationOption = {
    tooltip: { trigger: 'axis', formatter: (params: any) => `${stats[params[0].dataIndex].drg_name}<br/>偏差率: ${params[0].value}%` },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: stats.map((s: any) => s.drg_group), axisLabel: { fontSize: 11, rotate: 30 } },
    yAxis: { type: 'value', name: '偏差率(%)', axisLabel: { formatter: '{value}%' } },
    series: [{
      type: 'bar', barWidth: '50%',
      data: stats.map((s: any) => ({
        value: Math.round(s.avg_deviation * 10) / 10,
        itemStyle: { color: s.avg_deviation > 10 ? '#ef4444' : s.avg_deviation > 0 ? '#f59e0b' : '#10b981', borderRadius: [4,4,0,0] },
      })),
      label: { show: true, position: 'top', formatter: '{c}%', fontSize: 10 },
    }],
  };

  const cmiScatterOption = {
    tooltip: { trigger: 'item', formatter: (p: any) => `${stats[p.dataIndex].drg_name}<br/>病例数: ${p.value[0]}<br/>CMI: ${p.value[1]}<br/>次均费用: ¥${p.value[2]}` },
    grid: { left: '3%', right: '5%', bottom: '10%', top: '8%', containLabel: true },
    xAxis: { type: 'value', name: '病例数', position: 'bottom' },
    yAxis: { type: 'value', name: 'CMI值', max: 3 },
    series: [{
      type: 'scatter', symbolSize: (data: number[]) => Math.sqrt(data[2]) / 2,
      data: stats.map((s: any) => [s.total_cases, Math.round(s.avg_cmi * 100) / 100, Math.round(s.avg_cost)]),
      itemStyle: { color: '#8b5cf6', opacity: 0.7 },
    }],
  };

  const columns = [
    { title: 'DRG组', dataIndex: 'drg_group', key: 'group', width: 80, render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '病组名称', dataIndex: 'drg_name', key: 'name', width: 150 },
    { title: '病例数', dataIndex: 'total_cases', key: 'cases', width: 80, sorter: (a: any, b: any) => a.total_cases - b.total_cases },
    { title: '次均费用', dataIndex: 'avg_cost', key: 'cost', width: 100, render: (v: number) => <Text>¥{Math.round(v).toLocaleString()}</Text> },
    { title: '标准费用', dataIndex: 'avg_std_cost', key: 'std', width: 100, render: (v: number) => <Text type="secondary">¥{Math.round(v).toLocaleString()}</Text> },
    { title: '偏差率', dataIndex: 'avg_deviation', key: 'dev', width: 100, render: (v: number) => <Tag color={v > 10 ? 'red' : v > 0 ? 'orange' : 'green'}>{v > 0 ? '+' : ''}{Math.round(v*10)/10}%</Tag> },
    { title: 'CMI', dataIndex: 'avg_cmi', key: 'cmi', width: 70, render: (v: number) => <Text strong>{Math.round(v*100)/100}</Text> },
    { title: '权重', dataIndex: 'avg_weight', key: 'weight', width: 70, render: (v: number) => <Text>{Math.round(v*100)/100}</Text> },
    { title: '低风险死亡', dataIndex: 'low_risk_deaths', key: 'lrd', width: 90, render: (v: number) => v > 0 ? <Tag color="red">{v}例</Tag> : <Tag color="green">0</Tag> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>总病例数</span>} value={totalCases} prefix={<PieChartOutlined />} valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>总费用</span>} value={Math.round(totalCost / 10000)} suffix="万元" prefix={<DollarOutlined />} valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>平均CMI</span>} value={Math.round(avgCMI * 100) / 100} prefix={<RiseOutlined />} valueStyle={{ color: '#8b5cf6', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
        <Col xs={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13 }}>超预算病组</span>} value={highDeviation} suffix="个" prefix={<BarChartOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}><ChartCard title="次均费用 vs 标准费用对比" option={costDistOption} height={320} loading={loading} /></Col>
        <Col xs={24} lg={12}><ChartCard title="病组偏差率分析" option={deviationOption} height={320} loading={loading} /></Col>
      </Row>
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}><ChartCard title="病例数-CMI-费用散点图" option={cmiScatterOption} height={320} loading={loading} /></Col>
        <Col xs={24} lg={12}>
          <Card title="科室DRG对比" className="chart-card">
            <Table dataSource={deptData} columns={[
              { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 100 },
              { title: '病例数', dataIndex: 'total_cases', key: 'cases', width: 80 },
              { title: '次均费用', dataIndex: 'avg_cost', key: 'cost', width: 100, render: (v: number) => `¥${Math.round(v).toLocaleString()}` },
              { title: 'CMI', dataIndex: 'avg_cmi', key: 'cmi', width: 70, render: (v: number) => <Text strong>{Math.round(v*100)/100}</Text> },
              { title: '偏差率', dataIndex: 'avg_deviation', key: 'dev', width: 80, render: (v: number) => <Tag color={v > 10 ? 'red' : v > 0 ? 'orange' : 'green'}>{Math.round(v*10)/10}%</Tag> },
            ]} rowKey="dept_name" size="small" pagination={false} scroll={{ y: 240 }} />
          </Card>
        </Col>
      </Row>

      <Card title="DRG病组明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
        <Table dataSource={stats} columns={columns} rowKey="drg_group" size="small" pagination={false} scroll={{ x: 900 }} />
      </Card>
    </div>
  );
}
