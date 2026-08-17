import { useEffect, useState } from 'react';
import { Row, Col, Card, Spin, Table, Tag, Typography, Statistic, Progress, Space } from 'antd';
import {
  DollarOutlined, PieChartOutlined, BarChartOutlined, AlertOutlined,
  FundProjectionScreenOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiDrgStats, apiDrgMonthly, apiDrgDepartment, apiDrgCases } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function InsuranceDRG() {
  const { currentHospitalId } = useHospitalStore();
  const [stats, setStats] = useState<any[]>([]);
  const [monthly, setMonthly] = useState<any[]>([]);
  const [deptData, setDeptData] = useState<any[]>([]);
  const [cases, setCases] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiDrgStats(currentHospitalId),
      apiDrgMonthly(currentHospitalId),
      apiDrgDepartment(currentHospitalId),
      apiDrgCases(currentHospitalId, 1),
    ]).then(([st, mo, dept, ca]) => {
      setStats(st);
      setMonthly(mo);
      setDeptData(dept);
      setCases(ca.data);
      setTotal(ca.total);
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  useEffect(() => {
    if (!loading) {
      apiDrgCases(currentHospitalId, page).then(ca => {
        setCases(ca.data);
        setTotal(ca.total);
      });
    }
  }, [page]);

  if (loading) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;

  const totalCases = stats.reduce((s, r) => s + r.total_cases, 0);
  const avgCMI = stats.length > 0 ? stats.reduce((s, r) => s + r.avg_cmi * r.total_cases, 0) / totalCases : 0;
  const avgCost = stats.length > 0 ? stats.reduce((s, r) => s + r.avg_cost * r.total_cases, 0) / totalCases : 0;
  const overBudget = stats.filter((r: any) => r.avg_deviation > 10).length;
  const lowRiskDeaths = stats.reduce((s, r) => s + r.low_risk_deaths, 0);

  const monthlyOption = {
    color: ['#5b6ef5', '#8b5cf6', '#ef4444'],
    tooltip: { trigger: 'axis' },
    legend: { data: ['病例数', 'CMI值', '超预算病例'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
    grid: { left: '3%', right: '8%', bottom: '15%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: monthly.map((m: any) => m.record_month), axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: [
      { type: 'value', name: '病例数', position: 'left', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      { type: 'value', name: 'CMI', position: 'right', max: 2, splitLine: { show: false }, axisLabel: { color: '#64748b' } },
    ],
    series: [
      { name: '病例数', type: 'bar', barWidth: '30%', data: monthly.map((m: any) => m.total_cases), itemStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#818cf8' }, { offset: 1, color: '#5b6ef5' }] }, borderRadius: [6,6,0,0] } },
      { name: 'CMI值', type: 'line', yAxisIndex: 1, smooth: true, data: monthly.map((m: any) => Math.round(m.avg_cmi * 100) / 100), lineStyle: { width: 2.5 }, itemStyle: { color: '#8b5cf6' } },
      { name: '超预算病例', type: 'bar', barWidth: '30%', data: monthly.map((m: any) => m.over_budget_cases), itemStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#f87171' }, { offset: 1, color: '#ef4444' }] }, borderRadius: [6,6,0,0] } },
    ],
  };

  const deptOption = {
    color: ['#5b6ef5'],
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'value', axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' }, splitLine: { lineStyle: { color: '#f1f5f9' } } },
    yAxis: { type: 'category', data: deptData.map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
    series: [
      { name: '病例数', type: 'bar', data: deptData.map((d: any) => d.total_cases), itemStyle: { color: { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#818cf8' }, { offset: 1, color: '#5b6ef5' }] }, borderRadius: [0,6,6,0] } },
    ],
  };

  const drgDistOption = {
    color: ['#5b6ef5', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899'],
    tooltip: { trigger: 'item', formatter: '{b}: {c}例 ({d}%)' },
    legend: { type: 'scroll', bottom: 0, left: 'center', textStyle: { fontSize: 10, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['35%', '60%'], center: ['50%', '42%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      data: stats.slice(0, 8).map((s: any) => ({ name: s.drg_name, value: s.total_cases })),
    }],
  };

  const columns = [
    { title: 'DRG组', dataIndex: 'drg_group', key: 'group', width: 80,
      render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '病组名称', dataIndex: 'drg_name', key: 'name', width: 140 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 100 },
    { title: '病例数', dataIndex: 'case_count', key: 'count', width: 80, sorter: (a: any, b: any) => a.case_count - b.case_count },
    { title: '次均费用', dataIndex: 'avg_cost', key: 'cost', width: 100,
      render: (v: number) => <Text>¥{v?.toLocaleString()}</Text> },
    { title: '标准费用', dataIndex: 'standard_cost', key: 'std', width: 100,
      render: (v: number) => <Text type="secondary">¥{v?.toLocaleString()}</Text> },
    { title: '偏差率', dataIndex: 'deviation_rate', key: 'dev', width: 100,
      render: (v: number) => <Tag color={v > 10 ? 'red' : v > 0 ? 'orange' : 'green'}>{v > 0 ? '+' : ''}{v}%</Tag> },
    { title: 'CMI', dataIndex: 'cmi', key: 'cmi', width: 70,
      render: (v: number) => <Text strong>{Math.round(v * 100) / 100}</Text> },
    { title: '权重', dataIndex: 'weight', key: 'weight', width: 70 },
    { title: '月份', dataIndex: 'record_month', key: 'month', width: 80 },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>DRG总病例数</span>} value={totalCases}
              prefix={<PieChartOutlined />} valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>{stats.length} 个病组</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>平均CMI值</span>} value={Math.round(avgCMI * 100) / 100}
              prefix={<FundProjectionScreenOutlined />} valueStyle={{ color: '#8b5cf6', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>病例组合指数</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>次均费用</span>} value={Math.round(avgCost)}
              prefix={<DollarOutlined />} suffix="元" valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>加权平均</div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title={<span style={{ fontSize: 13, color: '#64748b' }}>超预算病组数</span>} value={overBudget}
              prefix={<AlertOutlined />} valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#94a3b8' }}>低风险死亡 {lowRiskDeaths} 例</div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}>
          <ChartCard title="DRG月度趋势分析" option={monthlyOption} height={340} loading={loading} />
        </Col>
        <Col xs={24} lg={6}>
          <ChartCard title="病组分布" option={drgDistOption} height={340} loading={loading} />
        </Col>
        <Col xs={24} lg={6}>
          <ChartCard title="科室病例数对比" option={deptOption} height={340} loading={loading} />
        </Col>
      </Row>

      <Card title="DRG病例明细" className="chart-card" style={{ marginTop: 16 }} styles={{ body: { padding: 0 } }}>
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
