import { Card, Tag, Row, Col, Typography, Space } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  SyncOutlined,
} from '@ant-design/icons';
import type { ReactNode } from 'react';

const { Title, Paragraph, Text } = Typography;

export interface FeatureItem {
  icon: ReactNode;
  name: string;
  desc: string;
  status: 'online' | 'dev' | 'planned';
}

export interface ModuleConfig {
  title: string;
  subtitle: string;
  description: string;
  features: FeatureItem[];
}

const statusMap = {
  online: { color: 'success', icon: <CheckCircleOutlined />, text: '已上线' },
  dev: { color: 'processing', icon: <SyncOutlined spin />, text: '开发中' },
  planned: { color: 'default', icon: <ClockCircleOutlined />, text: '规划中' },
};

export default function ModuleOverview({ config }: { config: ModuleConfig }) {
  const onlineCount = config.features.filter(f => f.status === 'online').length;
  const devCount = config.features.filter(f => f.status === 'dev').length;
  const plannedCount = config.features.filter(f => f.status === 'planned').length;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ marginBottom: 4 }}>{config.title}</Title>
        <Text type="secondary">{config.subtitle}</Text>
        <Paragraph style={{ marginTop: 12, marginBottom: 0, color: '#64748b', maxWidth: 800 }}>
          {config.description}
        </Paragraph>
      </div>

      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card size="small">
            <Space direction="vertical" size={0}>
              <Text type="secondary" style={{ fontSize: 12 }}>功能总数</Text>
              <Text strong style={{ fontSize: 24 }}>{config.features.length}</Text>
            </Space>
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Space direction="vertical" size={0}>
              <Text type="secondary" style={{ fontSize: 12 }}>已上线</Text>
              <Text strong style={{ fontSize: 24, color: '#10b981' }}>{onlineCount}</Text>
            </Space>
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Space direction="vertical" size={0}>
              <Text type="secondary" style={{ fontSize: 12 }}>开发中</Text>
              <Text strong style={{ fontSize: 24, color: '#5b6ef5' }}>{devCount}</Text>
            </Space>
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small">
            <Space direction="vertical" size={0}>
              <Text type="secondary" style={{ fontSize: 12 }}>规划中</Text>
              <Text strong style={{ fontSize: 24, color: '#94a3b8' }}>{plannedCount}</Text>
            </Space>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        {config.features.map((feature, idx) => {
          const st = statusMap[feature.status];
          return (
            <Col xs={24} sm={12} lg={8} xl={6} key={idx}>
              <Card
                hoverable
                size="small"
                style={{ height: '100%' }}
              >
                <Space direction="vertical" size={8} style={{ width: '100%' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <span style={{ fontSize: 24, color: '#5b6ef5' }}>{feature.icon}</span>
                    <Tag color={st.color} style={{ margin: 0, fontSize: 11 }}>
                      {st.icon} {st.text}
                    </Tag>
                  </div>
                  <Text strong style={{ fontSize: 14 }}>{feature.name}</Text>
                  <Text type="secondary" style={{ fontSize: 12, lineHeight: 1.5 }}>
                    {feature.desc}
                  </Text>
                </Space>
              </Card>
            </Col>
          );
        })}
      </Row>
    </div>
  );
}
