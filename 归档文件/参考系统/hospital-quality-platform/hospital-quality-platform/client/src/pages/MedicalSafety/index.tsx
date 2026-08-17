import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Row, Col, Statistic, Spin, Empty, Tag, Space, Typography } from 'antd';
import { TrophyOutlined, SafetyCertificateOutlined, RightOutlined, AlertOutlined, WarningOutlined } from '@ant-design/icons';
import { apiMedicalAdmin } from '../../services/api';

const { Title, Text, Paragraph } = Typography;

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
  stats: {
    totalModules: number;
    totalFunctions: number;
    yunnanFirst: number;
    safetyModules: number;
  };
  safety: ModuleItem[];
}

const moduleConfig: Record<string, { icon: React.ReactNode; color: string }> = {
  '不良事件管理': { icon: <AlertOutlined style={{ fontSize: 28, color: '#ef4444' }} />, color: '#ef4444' },
  '医疗纠纷管理': { icon: <WarningOutlined style={{ fontSize: 28, color: '#f59e0b' }} />, color: '#f59e0b' },
  '医疗风险管理': { icon: <SafetyCertificateOutlined style={{ fontSize: 28, color: '#5b6ef5' }} />, color: '#5b6ef5' },
};

export default function MedicalSafety() {
  const navigate = useNavigate();
  const [data, setData] = useState<MedicalAdminData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiMedicalAdmin().then((d) => {
      setData(d);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  if (loading) return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  if (!data) return <Empty description="数据加载失败" />;

  const { stats } = data;
  const safetySubs = data.safety.reduce((s, m) => s + m.functions.reduce((a, f) => a + f.subFunctions.length, 0), 0);

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ marginBottom: 4 }}>医疗安全管理</Title>
        <Text type="secondary">Medical Safety Management · 不良事件 · 医疗纠纷 · 风险管理</Text>
        <Paragraph style={{ marginTop: 12, marginBottom: 0, color: '#64748b', maxWidth: 900 }}>
          覆盖医疗安全全链条管理，包括不良事件主动上报与分级处置、医疗纠纷全过程跟踪与调解、
          医疗风险识别评估与AI预警，构建事前预防、事中控制、事后改进的闭环管理体系。
        </Paragraph>
      </div>

      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card size="small">
            <Statistic
              title="安全模块"
              value={stats.safetyModules}
              prefix={<SafetyCertificateOutlined style={{ color: '#5b6ef5' }} />}
              suffix="个"
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic title="子功能总数" value={safetySubs} suffix="项" />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic
              title="功能组"
              value={data.safety.reduce((s, m) => s + m.functions.length, 0)}
              suffix="组"
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic
              title="云南省第一"
              value={data.safety.reduce((s, m) => s + m.functions.reduce((a, f) => a + f.subFunctions.filter(sf => sf.isYunnanFirst).length, 0), 0)}
              prefix={<TrophyOutlined style={{ color: '#f59e0b' }} />}
              suffix="项"
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        {data.safety.map((mod) => {
          const totalSubs = mod.functions.reduce((s, f) => s + f.subFunctions.length, 0);
          const yunnanCount = mod.functions.reduce((s, f) => s + f.subFunctions.filter(sf => sf.isYunnanFirst).length, 0);
          const config = moduleConfig[mod.module_name] || { icon: <SafetyCertificateOutlined style={{ fontSize: 28, color: '#5b6ef5' }} />, color: '#5b6ef5' };

          return (
            <Col xs={24} sm={12} lg={8} key={mod.id}>
              <Card
                hoverable
                onClick={() => navigate(`/medical-safety/module/${mod.module_index}`)}
                style={{ height: '100%', cursor: 'pointer', borderTop: `3px solid ${config.color}` }}
                bodyStyle={{ padding: 20 }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 12 }}>
                  {config.icon}
                  <div style={{ flex: 1 }}>
                    <Text strong style={{ fontSize: 15 }}>{mod.module_name}</Text>
                  </div>
                </div>
                <Space size="small" wrap>
                  <Tag color="blue">{mod.functions.length} 功能组</Tag>
                  <Tag color="cyan">{totalSubs} 子功能</Tag>
                  {yunnanCount > 0 && <Tag color="gold" icon={<TrophyOutlined />}>{yunnanCount}</Tag>}
                  {mod.is_required && <Tag color="red">必选</Tag>}
                </Space>
                <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end', alignItems: 'center' }}>
                  <Text type="secondary" style={{ fontSize: 12 }}>查看详情</Text>
                  <RightOutlined style={{ fontSize: 12, color: '#94a3b8', marginLeft: 4 }} />
                </div>
              </Card>
            </Col>
          );
        })}
      </Row>
    </div>
  );
}
