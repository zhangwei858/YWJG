import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Row, Col, Statistic, Spin, Empty, Tag, Space, Typography } from 'antd';
import { TrophyOutlined, StarOutlined, RightOutlined } from '@ant-design/icons';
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
    flagshipModules: number;
    safetyModules: number;
  };
  flagship: ModuleItem[];
  safety: ModuleItem[];
}

const moduleIcons = ['📋', '🏥', '🔬', '📚', '📱', '💡', '⚙️', '📊', '🔧', '🔔'];

export default function MedicalAdmin() {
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
  const flagshipSubs = data.flagship.reduce((s, m) => s + m.functions.reduce((a, f) => a + f.subFunctions.length, 0), 0);

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ marginBottom: 4 }}>医务管理</Title>
        <Text type="secondary">Medical Affairs Management · 功能清单来源：大理州人民医院</Text>
        <Paragraph style={{ marginTop: 12, marginBottom: 0, color: '#64748b', maxWidth: 900 }}>
          面向医务管理部门，覆盖医政管理、医疗质量管理、医疗技术管理、培训考试等全业务域，
          支持依法执业动态授权、质量督查PDCA闭环、核心记录本线上化、医疗风险AI预警等核心能力。
        </Paragraph>
      </div>

      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card size="small">
            <Statistic
              title="旗舰版模块"
              value={stats.flagshipModules}
              prefix={<StarOutlined style={{ color: '#f59e0b' }} />}
              suffix="个"
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic title="子功能总数" value={flagshipSubs} suffix="项" />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic
              title="云南省第一"
              value={stats.yunnanFirst}
              prefix={<TrophyOutlined style={{ color: '#f59e0b' }} />}
              suffix="项"
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Statistic title="功能组" value={data.flagship.reduce((s, m) => s + m.functions.length, 0)} suffix="组" />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        {data.flagship.map((mod, idx) => {
          const totalSubs = mod.functions.reduce((s, f) => s + f.subFunctions.length, 0);
          const yunnanCount = mod.functions.reduce((s, f) => s + f.subFunctions.filter(sf => sf.isYunnanFirst).length, 0);

          return (
            <Col xs={24} sm={12} lg={8} xl={6} key={mod.id}>
              <Card
                hoverable
                onClick={() => navigate(`/medical-admin/module/${mod.module_index}`)}
                style={{ height: '100%', cursor: 'pointer' }}
                bodyStyle={{ padding: 20 }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 12 }}>
                  <span style={{ fontSize: 28 }}>{moduleIcons[idx % moduleIcons.length]}</span>
                  <div style={{ flex: 1 }}>
                    <Text strong style={{ fontSize: 15 }}>{mod.module_index}. {mod.module_name}</Text>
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
