import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Progress, Collapse, Statistic, Empty, Spin, Typography, Space, Badge } from 'antd';
import { CheckCircleOutlined, ExclamationCircleOutlined, CloseCircleOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiCoreSystems, apiCoreSystemsStats } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text, Paragraph } = Typography;

const statusConfig: Record<string, { color: string; icon: any }> = {
  '执行中': { color: '#10b981', icon: CheckCircleOutlined },
  '待落实': { color: '#f59e0b', icon: ExclamationCircleOutlined },
  '不合规': { color: '#ef4444', icon: CloseCircleOutlined },
};

export default function CoreSystems() {
  const { currentHospitalId } = useHospitalStore();
  const [systems, setSystems] = useState<any[]>([]);
  const [stats, setStats] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiCoreSystems(currentHospitalId),
      apiCoreSystemsStats(currentHospitalId),
    ]).then(([sys, st]) => {
      setSystems(sys);
      setStats(st);
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  const totalExec = (stats || []).reduce((s, r) => s + r.total, 0);
  const totalCompliant = (stats || []).reduce((s, r) => s + (r.executing || 0), 0);
  const overallRate = totalExec > 0 ? Math.round((totalCompliant / totalExec) * 100) : 0;

  // 各类别执行率图表
  const categoryChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (stats || []).map(s => s.category), axisLabel: { interval: 0 } },
    yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%' } },
    series: [
      {
        name: '平均执行率', type: 'bar', barWidth: '35%',
        data: (stats || []).map(s => Math.round((s.avg_rate || 0) * 10) / 10),
        itemStyle: { color: '#5b6ef5', borderRadius: [6, 6, 0, 0] },
        label: { show: true, position: 'top', formatter: '{c}%' },
      },
    ],
  };

  const columns = [
    { title: '制度名称', dataIndex: 'name', key: 'name', width: 180,
      render: (t: string) => <Text strong>{t}</Text> },
    { title: '类别', dataIndex: 'category', key: 'category', width: 100,
      render: (c: string) => <Tag color="blue">{c}</Tag> },
    { title: '执行科室', key: 'executions', width: 120, align: 'center' as const,
      render: (_: any, r: any) => <Badge count={r.executions?.length || 0} showZero color="#5b6ef5" /> },
    { title: '执行状态', key: 'status', width: 200,
      render: (_: any, r: any) => {
        const execs = r.executions || [];
        return (
          <Space size={4} wrap>
            {execs.slice(0, 3).map((e: any, i: number) => {
              const cfg = statusConfig[e.status];
              return <Tag key={i} color={cfg.color} style={{ fontSize: 11 }}>{e.deptName}: {e.status}</Tag>;
            })}
            {execs.length > 3 && <Tag>+{execs.length - 3}</Tag>}
          </Space>
        );
      } },
    { title: '平均完成率', key: 'rate', width: 180,
      render: (_: any, r: any) => {
        const execs = r.executions || [];
        if (execs.length === 0) return <Text type="secondary">-</Text>;
        const avg = execs.reduce((s: number, e: any) => s + e.completionRate, 0) / execs.length;
        const color = avg >= 85 ? '#10b981' : avg >= 60 ? '#f59e0b' : '#ef4444';
        return <Progress percent={Math.round(avg)} size="small" strokeColor={color} />;
      } },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="制度总数" value={18} prefix={<SafetyCertificateOutlined />} valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="整体执行率" value={overallRate} suffix="%" prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fffbe6, #fff1b8)' }}>
            <Statistic title="待落实" value={(stats || []).reduce((s, r) => s + (r.pending || 0), 0)} prefix={<ExclamationCircleOutlined />} valueStyle={{ color: '#d48806' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title="不合规" value={(stats || []).reduce((s, r) => s + (r.noncompliant || 0), 0)} prefix={<CloseCircleOutlined />} valueStyle={{ color: '#ef4444' }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={10}>
          <ChartCard title="各类别核心制度平均执行率" option={categoryChart} height={300} loading={loading} />
        </Col>
        <Col xs={24} lg={14}>
          <Card title="核心制度执行明细" loading={loading}>
            <Table
              columns={columns}
              dataSource={systems}
              rowKey="id"
              pagination={false}
              size="small"
              expandable={{
                expandedRowRender: (record: any) => {
                  const execs = record.executions || [];
                  if (execs.length === 0) return <Empty description="暂无执行记录" image={Empty.PRESENTED_IMAGE_SIMPLE} />;
                  return (
                    <div style={{ padding: '8px 0' }}>
                      <Paragraph type="secondary" style={{ marginBottom: 12 }}>
                        <Text strong>制度要求：</Text>{record.requirement}
                      </Paragraph>
                      <Table
                        size="small"
                        pagination={false}
                        rowKey="execId"
                        dataSource={execs}
                        columns={[
                          { title: '科室', dataIndex: 'deptName', key: 'dept', width: 120 },
                          { title: '状态', dataIndex: 'status', key: 'status', width: 100,
                            render: (s: string) => { const c = statusConfig[s]; return <Tag color={c.color} icon={<c.icon />}>{s}</Tag>; } },
                          { title: '完成率', dataIndex: 'completionRate', key: 'rate', width: 160,
                            render: (r: number) => {
                              const color = r >= 85 ? '#10b981' : r >= 60 ? '#f59e0b' : '#ef4444';
                              return <Progress percent={r} size="small" strokeColor={color} />;
                            } },
                          { title: '负责人', dataIndex: 'responsiblePerson', key: 'person', width: 100 },
                          { title: '最近检查', dataIndex: 'lastCheckDate', key: 'date', width: 120 },
                          { title: '存在问题', dataIndex: 'issues', key: 'issues',
                            render: (i: string) => i ? <Text type="danger" style={{ fontSize: 12 }}>{i}</Text> : <Text type="secondary">无</Text> },
                        ]}
                      />
                    </div>
                  );
                },
              }}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
