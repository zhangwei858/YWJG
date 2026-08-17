import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Card, Spin, Empty, Tag, Row, Col, Space, Typography, Badge, Button, Table, Statistic, Tooltip } from 'antd';
import {
  TrophyOutlined, ArrowLeftOutlined, CheckCircleOutlined, SyncOutlined,
  FireOutlined, BarChartOutlined, FileTextOutlined, FolderOutlined,
} from '@ant-design/icons';
import { apiMedicalAdmin, apiMedicalAdminActivities } from '../../services/api';
import { useHospitalStore } from '../../stores/hospital';
import ChartCard from '../../components/ChartCard';

const { Title, Text } = Typography;

interface SubFunction {
  name: string;
  quote?: number;
  isYunnanFirst?: boolean;
  isRequired?: boolean;
}
interface FunctionGroup {
  functionName: string;
  subFunctions: SubFunction[];
}
interface ModuleItem {
  id: number;
  version: string;
  module_index: number;
  module_name: string;
  module_quote: number;
  is_required: boolean;
  functions: FunctionGroup[];
}
interface MedicalAdminData {
  stats: Record<string, number>;
  basic: ModuleItem[];
  flagship: ModuleItem[];
  safety: ModuleItem[];
}
interface ActivityData {
  moduleName: string;
  stats: { label: string; value: number; suffix?: string; icon: string; color: string }[];
  typeStats: { type: string; count: number }[];
  activities: any[];
}

const iconMap: Record<string, React.ReactNode> = {
  total: <FileTextOutlined />,
  completed: <CheckCircleOutlined />,
  progress: <SyncOutlined />,
  priority: <FireOutlined />,
  rate: <BarChartOutlined />,
};

export default function ModuleDetail({ version }: { version: 'flagship' | 'safety' }) {
  const { index } = useParams();
  const navigate = useNavigate();
  const { currentHospitalId } = useHospitalStore();
  const [mod, setMod] = useState<ModuleItem | null>(null);
  const [activityData, setActivityData] = useState<ActivityData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiMedicalAdmin(),
      apiMedicalAdminActivities(Number(index), currentHospitalId, version),
    ]).then(([d, act]) => {
      const list = version === 'flagship' ? d.flagship : d.safety;
      const found = list.find((m: ModuleItem) => m.module_index === Number(index));
      setMod(found || null);
      setActivityData(act);
    }).catch(() => {}).finally(() => setLoading(false));
  }, [index, version, currentHospitalId]);

  if (loading) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  if (!mod) return <Empty description="未找到该模块" />;

  const totalSubs = mod.functions.reduce((s, f) => s + f.subFunctions.length, 0);
  const yunnanCount = mod.functions.reduce((s, f) => s + f.subFunctions.filter(sf => sf.isYunnanFirst).length, 0);
  const backPath = version === 'flagship' ? '/medical-admin' : '/medical-safety';

  // 活动类型分布图表
  const typeChartOption = activityData && activityData.typeStats.length > 0 ? {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 11 } },
    series: [{
      type: 'pie', radius: ['40%', '65%'], center: ['50%', '42%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 13, fontWeight: 'bold' } },
      data: activityData.typeStats.map((t, i) => ({
        name: t.type,
        value: t.count,
        itemStyle: { color: ['#5b6ef5', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899'][i % 8] },
      })),
    }],
  } : null;

  // 活动状态分布
  const statusData = activityData ? (() => {
    const m: Record<string, number> = {};
    activityData.activities.forEach(a => {
      const group = ['已完成', '已整改', '已干预', '已处理'].includes(a.status) ? '已完成' :
        ['进行中', '分析中', '调解中', '诉讼中'].includes(a.status) ? '进行中' : a.status;
      m[group] = (m[group] || 0) + 1;
    });
    return Object.entries(m).map(([name, value]) => ({ name, value }));
  })() : [];

  const statusChartOption = statusData.length > 0 ? {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: statusData.map(d => d.name) },
    yAxis: { type: 'value' },
    series: [{
      type: 'bar', barWidth: '40%',
      data: statusData.map((d, i) => ({
        value: d.value,
        itemStyle: {
          color: d.name === '已完成' ? '#10b981' : d.name === '进行中' ? '#f59e0b' : '#5b6ef5',
          borderRadius: [6, 6, 0, 0],
        },
      })),
      label: { show: true, position: 'top', fontSize: 12 },
    }],
  } : null;

  const activityColumns = [
    { title: '活动类型', dataIndex: 'activity_type', key: 'type', width: 100,
      render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '标题', dataIndex: 'title', key: 'title', width: 180,
      render: (v: string) => <Text strong style={{ fontSize: 13 }}>{v}</Text> },
    { title: '描述', dataIndex: 'description', key: 'desc', width: 250,
      render: (v: string) => <Text style={{ fontSize: 12, color: '#64748b' }}>{v}</Text> },
    { title: '科室', dataIndex: 'department', key: 'dept', width: 100 },
    { title: '负责人', dataIndex: 'responsible_person', key: 'person', width: 80 },
    { title: '优先级', dataIndex: 'priority', key: 'priority', width: 80,
      render: (v: string) => <Tag color={v === '高' ? 'red' : 'default'}>{v}</Tag> },
    { title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (s: string) => {
        const isDone = ['已完成', '已整改', '已干预', '已处理'].includes(s);
        const isProgress = ['进行中', '分析中', '调解中', '诉讼中'].includes(s);
        return <Tag color={isDone ? 'green' : isProgress ? 'orange' : 'blue'}>{s}</Tag>;
      } },
    { title: '关键指标', dataIndex: 'metrics', key: 'metrics', width: 200,
      render: (v: string) => v ? <Text style={{ fontSize: 12, color: '#94a3b8' }}>{v}</Text> : '-' },
    { title: '创建日期', dataIndex: 'created_date', key: 'date', width: 100 },
  ];

  return (
    <div className="page-container">
      {/* 模块标题 */}
      <div style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 12 }}>
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(backPath)} type="text" size="small" />
        <Title level={4} style={{ margin: 0 }}>{mod.module_index}. {mod.module_name}</Title>
        <Space size="small">
          <Tag color="blue">{mod.functions.length} 功能组</Tag>
          <Tag color="cyan">{totalSubs} 子功能</Tag>
          {yunnanCount > 0 && <Tag color="gold" icon={<TrophyOutlined />}>云南省第一 ×{yunnanCount}</Tag>}
          {mod.is_required && <Tag color="red">必选</Tag>}
        </Space>
      </div>

      {/* 统计卡片 */}
      {activityData && activityData.stats.length > 0 && (
        <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
          {activityData.stats.map((s, i) => (
            <Col xs={12} sm={8} lg={4} xl={4} key={i}>
              <Card className="stat-card" bordered={false} style={{
                background: `linear-gradient(135deg, ${s.color}15, ${s.color}08)`,
                borderTop: `3px solid ${s.color}`,
              }}>
                <Statistic
                  title={<span style={{ fontSize: 12, color: '#64748b' }}>{s.label}</span>}
                  value={s.value}
                  suffix={s.suffix || ''}
                  prefix={iconMap[s.icon]}
                  valueStyle={{ color: s.color, fontSize: 26, fontWeight: 700 }}
                />
              </Card>
            </Col>
          ))}
        </Row>
      )}

      {/* 图表区域 */}
      {typeChartOption && statusChartOption && (
        <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
          <Col xs={24} lg={12}>
            <ChartCard title="活动类型分布" option={typeChartOption} height={280} loading={loading} />
          </Col>
          <Col xs={24} lg={12}>
            <ChartCard title="活动状态统计" option={statusChartOption} height={280} loading={loading} />
          </Col>
        </Row>
      )}

      {/* 活动明细表 */}
      {activityData && activityData.activities.length > 0 && (
        <Card title={<Space><FolderOutlined /> 运行数据明细</Space>} className="chart-card" style={{ marginBottom: 16 }} styles={{ body: { padding: 0 } }}>
          <Table
            dataSource={activityData.activities}
            columns={activityColumns}
            rowKey="id"
            size="small"
            pagination={{ pageSize: 8, showTotal: (t) => `共 ${t} 条` }}
            scroll={{ x: 1100 }}
          />
        </Card>
      )}

      {/* 功能清单 */}
      <Card title={<Space><FileTextOutlined /> 功能清单</Space>} className="chart-card">
        {mod.functions.map((func, fi) => (
          <div key={fi} style={{ marginBottom: 20, paddingLeft: 12, borderLeft: '3px solid #5b6ef5' }}>
            <Space size="small" style={{ marginBottom: 10 }}>
              <Text strong style={{ color: '#5b6ef5', fontSize: 15 }}>{func.functionName}</Text>
              <Tag>{func.subFunctions.length} 项</Tag>
            </Space>
            <Row gutter={[8, 8]}>
              {func.subFunctions.map((sub, si) => (
                <Col xs={24} sm={12} lg={8} xl={6} key={si}>
                  <div style={{
                    padding: '8px 12px', background: '#f8fafc', borderRadius: 6,
                    border: '1px solid #f1f5f9', fontSize: 13, lineHeight: 1.5,
                    display: 'flex', alignItems: 'flex-start', gap: 6, minHeight: 38,
                  }}>
                    {sub.isYunnanFirst && <TrophyOutlined style={{ color: '#f59e0b', fontSize: 14, marginTop: 2, flexShrink: 0 }} />}
                    {sub.isRequired && <Badge status="error" style={{ marginTop: 5, flexShrink: 0 }} />}
                    <span>{sub.name}</span>
                    {sub.quote && sub.quote > 0 && (
                      <Tag color="green" style={{ marginLeft: 'auto', fontSize: 11, flexShrink: 0 }}>{sub.quote}万</Tag>
                    )}
                  </div>
                </Col>
              ))}
            </Row>
          </div>
        ))}
      </Card>
    </div>
  );
}
