# Flaskr 评论与点赞功能使用说明

本文档介绍 Flaskr 博客项目新增的评论和点赞功能的使用方法。

## 功能概述

### 评论功能
- 已登录用户可对文章发布评论
- 评论按发布时间倒序排列
- 仅文章作者可删除自己文章下的评论
- 评论发布/删除通过 Flash 消息反馈

### 点赞功能
- 已登录用户可对文章和评论点赞/取消点赞
- 单用户对同一内容仅可点赞 1 次
- 文章列表和详情页显示点赞数
- 点赞按钮区分"已点赞/未点赞"状态

---

## 数据库迁移步骤

### 1. 重新初始化数据库（开发环境）

如果是全新部署，直接运行：

```bash
flask --app flaskr init-db
```

### 2. 现有数据库迁移（生产环境）

如果已有数据需要保留，请执行以下 SQL：

```sql
-- 创建评论表
CREATE TABLE IF NOT EXISTS comment (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  author_id INTEGER NOT NULL,
  created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  body TEXT NOT NULL,
  FOREIGN KEY (post_id) REFERENCES post (id) ON DELETE CASCADE,
  FOREIGN KEY (author_id) REFERENCES user (id)
);

-- 创建点赞表
CREATE TABLE IF NOT EXISTS like_record (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  target_id INTEGER NOT NULL,
  target_type TEXT NOT NULL CHECK(target_type IN ('post', 'comment')),
  created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES user (id),
  UNIQUE (user_id, target_id, target_type)
);
```

---

## 功能测试步骤

### 运行测试

```bash
# 运行所有测试
python -m pytest tests/ -v

# 仅运行评论和点赞测试
python -m pytest tests/test_comments_likes.py -v
```

### 手动测试步骤

1. **启动应用**
   ```bash
   flask --app flaskr run --debug
   ```

2. **注册用户并登录**
   - 访问 http://127.0.0.1:5000/auth/register 注册账号
   - 访问 http://127.0.0.1:5000/auth/login 登录

3. **创建文章**
   - 点击 "New" 按钮创建新文章

4. **测试评论功能**
   - 点击文章标题进入详情页
   - 在评论框中输入内容，点击 "Post Comment"
   - 验证评论显示在评论列表中
   - 作为文章作者，可以删除评论

5. **测试点赞功能**
   - 在文章详情页点击 "Like" 按钮点赞文章
   - 按钮变为 "Liked" 状态
   - 再次点击取消点赞
   - 对评论进行同样的点赞测试

---

## API 路由说明

### 评论相关路由

| 路由 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/<int:id>` | GET | 文章详情页（含评论列表） | 公开 |
| `/<int:post_id>/comment` | POST | 添加评论 | 需登录 |
| `/<int:post_id>/comment/<int:comment_id>/delete` | POST | 删除评论 | 仅文章作者 |

### 点赞相关路由

| 路由 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/<int:post_id>/like` | POST | 点赞/取消点赞文章 | 需登录 |
| `/comment/<int:comment_id>/like` | POST | 点赞/取消点赞评论 | 需登录 |

---

## 文件变更说明

### 新增文件

- `flaskr/templates/blog/detail.html` - 文章详情页模板（含评论和点赞UI）
- `tests/test_comments_likes.py` - 评论和点赞功能测试

### 修改文件

- `flaskr/schema.sql` - 新增 comment 和 like_record 表
- `flaskr/blog.py` - 新增评论和点赞相关路由
- `flaskr/templates/blog/index.html` - 添加点赞数和详情页链接
- `flaskr/static/style.css` - 添加评论和点赞样式

---

## 数据库表结构

### comment 表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PRIMARY KEY | 评论ID |
| post_id | INTEGER NOT NULL | 所属文章ID |
| author_id | INTEGER NOT NULL | 评论作者ID |
| created | TIMESTAMP | 创建时间 |
| body | TEXT NOT NULL | 评论内容 |

### like_record 表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PRIMARY KEY | 点赞ID |
| user_id | INTEGER NOT NULL | 点赞用户ID |
| target_id | INTEGER NOT NULL | 被点赞对象ID |
| target_type | TEXT NOT NULL | 类型：'post' 或 'comment' |
| created | TIMESTAMP | 创建时间 |

唯一索引：`UNIQUE (user_id, target_id, target_type)` 确保单用户单内容仅可点赞一次

---

## 注意事项

1. **权限控制**：只有文章作者可以删除该文章下的评论
2. **数据关联**：文章删除时，关联的评论会自动删除（级联删除）
3. **点赞切换**：点赞是切换行为，再次点击取消点赞
4. **兼容性**：所有功能兼容原有 SQLite 数据库
