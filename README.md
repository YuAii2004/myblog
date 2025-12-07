# 我的 Flask 博客

- 使用 Flask 实现简单博客（新增、编辑、调整文章顺序）
- 前端有自定义封面大图，文章列表展示
- 使用 SQLite 本地数据库保存文章
- 部署在阿里云 ECS 上：
  - Gunicorn 运行 Flask 应用（127.0.0.1:8000）
  - Nginx 反向代理 80/443 端口
  - 使用自签名证书配置 HTTPS：`https://yuaii1223.cn`

本仓库用于科研实践课程作业演示：
- 使用 Git 在终端管理代码
- 使用 GitHub 仓库与 Pull Request 完成协作流程

