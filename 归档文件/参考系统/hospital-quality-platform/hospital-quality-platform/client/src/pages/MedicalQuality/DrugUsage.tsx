import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Statistic, Typography, Progress, Space } from 'antd';
import { ExperimentOutlined, AuditOutlined, WarningOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiDrugUsage, apiDrugUsageStats } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

export default function DrugUsage() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<any>(null);
  const [stats, setStats] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiDrugUsage(currentHospitalId, page, 15),
      apiDrugUsageStats(currentHospitalId),
    ]).then(([d, s]) => { setData(d); setStats(s); }).finally(() => setLoading(false));
  }, [currentHospitalId, page]);

  const totalAudit = (stats || []).reduce((s, r) => s + (r.total_audit || 0), 0);
  const totalUnreasonable = (stats || []).reduce((s, r) => s + (r.total_unreasonable || 0), 0);
  const overallRate = totalAudit > 0 ? Math.round((totalUnreasonable / totalAudit) * 1000) / 10 : 0;

  // 各类药物使用率对比
  const usageChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['平均使用率(%)', '平均DDDs'], bottom: 0 },
    grid: { left: '3%', right: '6%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats || []).map(s => s.drug_category), axisLabel: { rotate: 20 } },
    yAxis: [
      { type: 'value', name: '使用率(%)' },
      { type: 'value', name: 'DDDs' },
    ],
    series: [
      { name: '平均使用率(%)', type: 'bar', barWidth: '30%',
        data: (stats || []).map(s => Math.round((s.avg_usage || 0) * 10) / 10),
        itemStyle: { color: '#5b6ef5', borderRadius: [6, 6, 0, 0] } },
      { name: '平均DDDs', type: 'line', yAxisIndex: 1, smooth: true,
        data: (stats || []).map(s => Math.round((s.avg_ddd || 0) * 10) / 10),
        itemStyle: { color: '#f59e0b' }, lineStyle: { width: 2 }, symbolSize: 7 },
    ],
  };

  // 不合理用药率
  const unreasonableChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '6%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    yAxis: { type: 'category', data: (stats || []).map(s => s.drug_category), inverse: true },
    series: [{
      type: 'bar', barWidth: '50%',
      data: (stats || []).map(s => ({
        value: s.unreasonable_rate || 0,
        itemStyle: {
          color: (s.unreasonable_rate || 0) > 10 ? '#ef4444' : (s.unreasonable_rate || 0) > 5 ? '#f59e0b' : '#10b981',
          borderRadius: [0, 4, 4, 0],
        },
      })),
      label: { show: true, position: 'right', formatter: '{c}%' },
    }],
  };

  const columns = [
    { title: '统计月份', dataIndex: 'record_month', key: 'month', width: 100 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 120 },
    { title: '药物类别', dataIndex: 'drug_category', key: 'category', width: 130,
      render: (c: string) => <Tag color="blue">{c}</Tag> },
    { title: '使用率', dataIndex: 'usage_rate', key: 'usage', width: 140,
      render: (r: number) => <Progress percent={r} size="small" strokeColor="#5b6ef5" format={() => `${r}%`} /> },
    { title: 'DDDs', dataIndex: 'ddd_value', key: 'ddd', width: 90, align: 'center' as const,
      render: (v: number) => <Text strong>{v}</Text> },
    { title: '审核数', dataIndex: 'audit_count', key: 'audit', width: 80, align: 'center' as const },
    { title: '不合理数', dataIndex: 'unreasonable_count', key: 'unreasonable', width: 90, align: 'center' as const,
      render: (c: number) => c > 0 ? <Text type="danger" strong>{c}</Text> : <Text type="secondary">0</Text> },
    { title: '不合理率', key: 'rate', width: 120,
      render: (_: any, r: any) => {
        const rate = r.audit_count > 0 ? Math.round((r.unreasonable_count / r.audit_count) * 1000) / 10 : 0;
        const color = rate > 10 ? '#ef4444' : rate > 5 ? '#f59e0b' : '#10b981';
        return <Text strong style={{ color }}>{rate}%</Text>;
      } },
    { title: '状态', dataIndex: 'status', key: 'status', width: 80,
      render: (s: string) => <Tag color={s === '预警' ? 'error' : 'success'}>{s}</Tag> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="审核总例数" value={totalAudit} prefix={<AuditOutlined />} valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title="不合理用药" value={totalUnreasonable} suffix="例" prefix={<WarningOutlined />} valueStyle={{ color: '#ef4444' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fffbe6, #fff1b8)' }}>
            <Statistic title="不合理率" value={overallRate} suffix="%" prefix={<ExperimentOutlined />} valueStyle={{ color: '#d48806' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="达标科室" value={(stats || []).filter(s => (s.unreasonable_rate || 0) <= 10).length} suffix={`/${stats.length}`} prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}>
          <ChartCard title="各类药物使用率与DDDs对比" option={usageChart} height={340} loading={loading} />
        </Col>
        <Col xs={24} lg={12}>
          <ChartCard title="各类药物不合理用药率" option={unreasonableChart} height={340} loading={loading} />
        </Col>
      </Row>

      <Card title="合理用药审核明细" style={{ marginTop: 16 }}>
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
