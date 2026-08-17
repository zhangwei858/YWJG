import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Statistic, Typography, Space } from 'antd';
import { TeamOutlined, FileSearchOutlined, WarningOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiWardRounds, apiWardRoundsStats } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

const levelColors: Record<string, string> = {
  '一级查房(住院医师)': '#10b981',
  '二级查房(主治医师)': '#5b6ef5',
  '三级查房(主任/副主任医师)': '#8b5cf6',
};

export default function WardRounds() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<any>(null);
  const [stats, setStats] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiWardRounds(currentHospitalId, page, 15),
      apiWardRoundsStats(currentHospitalId),
    ]).then(([d, s]) => { setData(d); setStats(s); }).finally(() => setLoading(false));
  }, [currentHospitalId, page]);

  const totalRounds = (stats || []).reduce((s, r) => s + r.count, 0);
  const totalIssues = (stats || []).reduce((s, r) => s + (r.issue_count || 0), 0);
  const avgQuality = stats.length > 0
    ? Math.round(((stats || []).reduce((s, r) => s + (r.avg_quality || 0), 0) / stats.length) * 10) / 10
    : 0;

  const chartOption = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['查房次数', '平均质量分'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats || []).map(s => s.round_level.substring(0, s.round_level.indexOf('('))) },
    yAxis: [
      { type: 'value', name: '次数' },
      { type: 'value', name: '质量分', min: 70, max: 100 },
    ],
    series: [
      { name: '查房次数', type: 'bar', barWidth: '30%',
        data: (stats || []).map(s => s.count),
        itemStyle: { color: '#5b6ef5', borderRadius: [6, 6, 0, 0] },
        label: { show: true, position: 'top' } },
      { name: '平均质量分', type: 'line', yAxisIndex: 1, smooth: true,
        data: (stats || []).map(s => Math.round((s.avg_quality || 0) * 10) / 10),
        lineStyle: { width: 3, color: '#10b981' }, symbolSize: 8,
        itemStyle: { color: '#10b981' } },
    ],
  };

  const columns = [
    { title: '查房日期', dataIndex: 'round_date', key: 'date', width: 120 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 120 },
    { title: '查房级别', dataIndex: 'round_level', key: 'level', width: 200,
      render: (l: string) => <Tag color={levelColors[l]}>{l}</Tag> },
    { title: '查房医师', dataIndex: 'doctor_name', key: 'doctor', width: 100 },
    { title: '查房人数', dataIndex: 'patient_count', key: 'count', width: 90, align: 'center' as const },
    { title: '记录质量分', dataIndex: 'record_quality', key: 'quality', width: 140,
      render: (q: number) => {
        const color = q >= 90 ? '#10b981' : q >= 80 ? '#f59e0b' : '#ef4444';
        return <Text strong style={{ color }}>{q}</Text>;
      } },
    { title: '存在问题', dataIndex: 'issues', key: 'issues',
      render: (i: string) => i ? <Text type="danger" style={{ fontSize: 12 }}>{i}</Text> : <Text type="secondary">无</Text> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (s: string) => <Tag color="success">{s}</Tag> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="查房总次数" value={totalRounds} prefix={<TeamOutlined />} valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="平均质量分" value={avgQuality} suffix="分" prefix={<FileSearchOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fffbe6, #fff1b8)' }}>
            <Statistic title="存在问题记录" value={totalIssues} prefix={<WarningOutlined />} valueStyle={{ color: '#d48806' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title="三级查房覆盖率" value={100} suffix="%" valueStyle={{ color: '#8b5cf6' }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={10}>
          <ChartCard title="各级别查房执行情况" option={chartOption} height={320} loading={loading} />
        </Col>
        <Col xs={24} lg={14}>
          <Card title="查房记录明细">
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
        </Col>
      </Row>
    </div>
  );
}
