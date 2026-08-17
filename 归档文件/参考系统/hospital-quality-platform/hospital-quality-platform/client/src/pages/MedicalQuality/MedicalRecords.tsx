import { useEffect, useState } from 'react';
import { Card, Table, Tag, Row, Col, Statistic, Typography, Progress } from 'antd';
import { FileTextOutlined, CheckCircleOutlined, WarningOutlined, FileSearchOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiMedicalRecords, apiMedicalRecordsStats } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

const gradeColors: Record<string, string> = {
  '甲级': '#10b981', '乙级': '#f59e0b', '丙级': '#ef4444',
};

export default function MedicalRecords() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<any>(null);
  const [stats, setStats] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiMedicalRecords(currentHospitalId, page, 15),
      apiMedicalRecordsStats(currentHospitalId),
    ]).then(([d, s]) => { setData(d); setStats(s); }).finally(() => setLoading(false));
  }, [currentHospitalId, page]);

  const totalRecords = (stats || []).reduce((s, r) => s + r.count, 0);
  const totalGradeA = (stats || []).reduce((s, r) => s + (r.grade_a || 0), 0);
  const totalDefects = (stats || []).reduce((s, r) => s + (r.total_defects || 0), 0);
  const gradeARate = totalRecords > 0 ? Math.round((totalGradeA / totalRecords) * 100) : 0;

  // 科室病历质量对比（横向柱状图）
  const deptChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '6%', bottom: '3%', top: '5%', containLabel: true },
    xAxis: { type: 'value', min: 70, max: 100, axisLabel: { formatter: '{value}分' } },
    yAxis: { type: 'category', data: (stats || []).map(s => s.dept_name), inverse: true },
    series: [{
      type: 'bar', barWidth: '50%',
      data: (stats || []).map(s => ({
        value: Math.round((s.avg_score || 0) * 10) / 10,
        itemStyle: {
          color: (s.avg_score || 0) >= 90 ? '#10b981' : (s.avg_score || 0) >= 80 ? '#f59e0b' : '#ef4444',
          borderRadius: [0, 4, 4, 0],
        },
      })),
      label: { show: true, position: 'right', formatter: '{c}分' },
    }],
  };

  // 病历等级堆叠图
  const gradeChart = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['甲级', '乙级', '丙级'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '5%', containLabel: true },
    xAxis: { type: 'category', data: (stats || []).map(s => s.dept_name), axisLabel: { rotate: 30 } },
    yAxis: { type: 'value' },
    series: [
      { name: '甲级', type: 'bar', stack: 'total', data: (stats || []).map(s => s.grade_a || 0), itemStyle: { color: '#10b981' } },
      { name: '乙级', type: 'bar', stack: 'total', data: (stats || []).map(s => s.grade_b || 0), itemStyle: { color: '#f59e0b' } },
      { name: '丙级', type: 'bar', stack: 'total', data: (stats || []).map(s => s.grade_c || 0), itemStyle: { color: '#ef4444' } },
    ],
  };

  const columns = [
    { title: '检查日期', dataIndex: 'check_date', key: 'date', width: 120 },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 120 },
    { title: '病历类型', dataIndex: 'record_type', key: 'type', width: 100,
      render: (t: string) => <Tag color="blue">{t}</Tag> },
    { title: '患者', dataIndex: 'patient_name', key: 'patient', width: 80 },
    { title: '质量评分', dataIndex: 'score', key: 'score', width: 180,
      render: (s: number) => {
        const color = s >= 90 ? '#10b981' : s >= 80 ? '#f59e0b' : '#ef4444';
        return <Progress percent={s} size="small" strokeColor={color} format={() => `${s}分`} />;
      } },
    { title: '等级', dataIndex: 'status', key: 'status', width: 80,
      render: (s: string) => <Tag color={gradeColors[s]}>{s}</Tag> },
    { title: '缺陷数', dataIndex: 'defect_count', key: 'defects', width: 70, align: 'center' as const,
      render: (c: number) => c > 0 ? <Text type="danger" strong>{c}</Text> : <Text type="secondary">0</Text> },
    { title: '缺陷描述', dataIndex: 'defects', key: 'defect_desc',
      render: (d: string) => d ? <Text type="warning" style={{ fontSize: 12 }}>{d}</Text> : <Text type="secondary">-</Text> },
    { title: '检查人', dataIndex: 'checker', key: 'checker', width: 90 },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="抽查病历总数" value={totalRecords} prefix={<FileTextOutlined />} valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="病历甲级率" value={gradeARate} suffix="%" prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fffbe6, #fff1b8)' }}>
            <Statistic title="缺陷总数" value={totalDefects} prefix={<WarningOutlined />} valueStyle={{ color: '#d48806' }} />
          </Card>
        </Col>
        <Col xs={24} sm={6}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic title="目标甲级率" value={95} suffix="%" prefix={<FileSearchOutlined />} valueStyle={{ color: '#8b5cf6' }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}>
          <ChartCard title="各科室病历平均质量分" option={deptChart} height={340} loading={loading} />
        </Col>
        <Col xs={24} lg={12}>
          <ChartCard title="各科室病历等级分布" option={gradeChart} height={340} loading={loading} />
        </Col>
      </Row>

      <Card title="病历质控明细" style={{ marginTop: 16 }}>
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
