import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Select, Segmented, Progress, Statistic, Empty, Spin, Typography, Space } from 'antd';
import { AimOutlined, RiseOutlined, FallOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiIndicatorLatest, apiIndicators, apiDeptComparison } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

const complianceColors: Record<string, string> = {
  '达标': '#10b981', '黄色预警': '#f59e0b', '红色预警': '#ef4444',
};

export default function Indicators() {
  const { currentHospitalId } = useHospitalStore();
  const [latest, setLatest] = useState<any[]>([]);
  const [allIndicators, setAllIndicators] = useState<any[]>([]);
  const [selectedIndicator, setSelectedIndicator] = useState<number>(3);
  const [deptData, setDeptData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiIndicatorLatest(currentHospitalId),
      apiIndicators(),
    ]).then(([lat, all]) => {
      setLatest(lat);
      setAllIndicators(all);
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  useEffect(() => {
    apiDeptComparison(currentHospitalId, selectedIndicator).then(setDeptData);
  }, [currentHospitalId, selectedIndicator]);

  // 统计
  const compliant = latest.filter(r => r.compliance === '达标').length;
  const yellowAlert = latest.filter(r => r.compliance === '黄色预警').length;
  const redAlert = latest.filter(r => r.compliance === '红色预警').length;

  // 科室对比图表
  const depts = deptData?.departments || [];
  const indicator = deptData?.indicator;
  const deptBarOption = depts.length > 0 ? {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: depts.map((d: any) => d.deptName), bottom: 0, type: 'scroll' },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: ['1月','2月','3月','4月','5月','6月','7月'] },
    yAxis: { type: 'value', name: indicator?.unit },
    series: depts.map((d: any, i: number) => {
      const colors = ['#5b6ef5', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899'];
      return {
        name: d.deptName,
        type: 'bar',
        data: d.data.map((r: any) => r.value),
        itemStyle: { color: colors[i % colors.length], borderRadius: [4, 4, 0, 0] },
      };
    }),
  } : {};

  // 目标线
  if (indicator && depts.length > 0) {
    deptBarOption.series.push({
      name: '目标值', type: 'line', data: Array(7).fill(indicator.target_value),
      lineStyle: { type: 'dashed', color: '#ef4444', width: 2 }, symbol: 'none',
    });
    deptBarOption.legend.data.push('目标值');
  }

  const columns = [
    {
      title: '指标名称', dataIndex: 'name', key: 'name', width: 200,
      render: (text: string, r: any) => (
        <div>
          <Text strong>{text}</Text>
          <div style={{ fontSize: 11, color: '#cbd5e1' }}>{r.description}</div>
        </div>
      ),
    },
    { title: '类别', dataIndex: 'category', key: 'category', width: 100,
      render: (c: string) => <Tag>{c}</Tag> },
    { title: '最新值', key: 'value', width: 120, align: 'center' as const,
      render: (_: any, r: any) => (
        <span style={{ fontSize: 16, fontWeight: 700, color: complianceColors[r.compliance] }}>
          {r.value}{r.unit}
        </span>
      ) },
    { title: '目标值', dataIndex: 'target_value', key: 'target', width: 100, align: 'center' as const,
      render: (v: number, r: any) => `${v}${r.unit}` },
    { title: '预警阈值', dataIndex: 'warning_threshold', key: 'threshold', width: 100, align: 'center' as const,
      render: (v: number, r: any) => <Text type="secondary">{v}{r.unit}</Text> },
    { title: '方向', dataIndex: 'direction', key: 'direction', width: 90,
      render: (d: string) => {
        if (d === '越高越好') return <Tag icon={<RiseOutlined />} color="success">越高越好</Tag>;
        if (d === '越低越好') return <Tag icon={<FallOutlined />} color="error">越低越好</Tag>;
        return <Tag color="warning">适中</Tag>;
      } },
    { title: '达标情况', dataIndex: 'compliance', key: 'compliance', width: 110, align: 'center' as const,
      render: (c: string) => <Tag color={complianceColors[c]}>{c}</Tag> },
    { title: '来源', dataIndex: 'source', key: 'source', width: 120,
      render: (s: string) => <Text type="secondary" style={{ fontSize: 12 }}>{s}</Text> },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="达标指标" value={compliant} suffix="项" prefix={<AimOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fffbe6, #fff1b8)' }}>
            <Statistic title="黄色预警" value={yellowAlert} suffix="项" prefix={<FallOutlined />} valueStyle={{ color: '#d48806' }} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title="红色预警" value={redAlert} suffix="项" prefix={<FallOutlined />} valueStyle={{ color: '#ef4444' }} />
          </Card>
        </Col>
      </Row>

      <Card title="科室指标对比分析" style={{ marginTop: 16 }}>
        <Space style={{ marginBottom: 16 }}>
          <Text>选择指标：</Text>
          <Select
            value={selectedIndicator}
            onChange={setSelectedIndicator}
            style={{ width: 280 }}
            options={allIndicators.map((i: any) => ({ value: i.id, label: `${i.name} (${i.category})` }))}
          />
          {indicator && (
            <Space style={{ marginLeft: 16 }}>
              <Tag color="blue">目标值: {indicator.target_value}{indicator.unit}</Tag>
              <Tag color="orange">预警阈值: {indicator.warning_threshold}{indicator.unit}</Tag>
              <Tag>{indicator.direction}</Tag>
            </Space>
          )}
        </Space>
        {depts.length > 0 ? (
          <ChartCard title="" option={deptBarOption} height={340} />
        ) : (
          <Empty description="暂无科室数据" style={{ padding: 60 }} />
        )}
      </Card>

      <Card title="指标达标情况明细" style={{ marginTop: 16 }}>
        <Table
          columns={columns}
          dataSource={latest}
          rowKey="id"
          loading={loading}
          pagination={false}
          size="middle"
          scroll={{ x: 1000 }}
        />
      </Card>
    </div>
  );
}
