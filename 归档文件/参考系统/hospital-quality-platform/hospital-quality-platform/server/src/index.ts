import express from 'express';
import cors from 'cors';
import { seedData } from './seed.js';
import routes from './routes/index.js';

const app = express();
const PORT = 3001;

app.use(cors());
app.use(express.json());

// 初始化数据库 & 种子数据
seedData();

// API路由
app.use('/api', routes);

// 健康检查
app.get('/api/health', (_req, res) => {
  res.json({ status: 'ok', timestamp: new Date().toISOString() });
});

app.listen(PORT, () => {
  console.log(`\n[server] 医院质量管理平台后端已启动: http://localhost:${PORT}`);
  console.log(`[server] API地址: http://localhost:${PORT}/api\n`);
});
