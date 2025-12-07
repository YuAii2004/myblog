import os
from datetime import datetime

from flask import (
    Flask, render_template, request,
    redirect, url_for, abort
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

# ===== 基本配置 =====

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)

# SQLite 数据库：放在当前目录 blog.db
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "blog.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# 上传图片的目录：static/uploads
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# 允许上传的图片类型
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

db = SQLAlchemy(app)


def allowed_file(filename: str) -> bool:
    """判断文件扩展名是否允许"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ===== 数据库模型 =====

class Post(db.Model):
    """文章表"""
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)      # 标题
    body = db.Column(db.Text, nullable=False)              # 正文
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sort_order = db.Column(db.Integer, default=0)          # 手动排序
    bg_image = db.Column(db.String(255), nullable=True)    # ✅ 每篇文章自己的背景图路径，如 "uploads/xxx.jpg"


class SiteConfig(db.Model):
    """站点外观配置（只用一条记录）"""
    __tablename__ = "site_config"

    id = db.Column(db.Integer, primary_key=True)
    cover_title = db.Column(db.String(200), default="我的博客")           # 封面大标题
    cover_subtitle = db.Column(db.String(200), default="记录生活与学习")  # 封面副标题
    cover_image = db.Column(db.String(255), nullable=True)               # 封面图片相对路径，如 "uploads/xx.jpg"


# ===== 路由：前台页面 =====

@app.route("/")
def index():
    # 获取站点配置（就一条）
    config = SiteConfig.query.first()
    # 文章按 sort_order 升序，再按时间倒序
    posts = Post.query.order_by(Post.sort_order.asc(), Post.created_at.desc()).all()
    return render_template("index.html", posts=posts, config=config)


@app.route("/post/<int:post_id>")
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    config = SiteConfig.query.first()
    # 这样模板里可以用 post.bg_image 或 config.cover_image
    return render_template("post.html", post=post, config=config)



@app.route("/new", methods=["GET", "POST"])
def new_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()

        if not title or not body:
            error = "标题和内容都不能为空。"
            return render_template("new_post.html", error=error, title=title, body=body)

        # 处理文章背景图（可选）
        bg_image_path = None
        file = request.files.get("bg_image")
        if file and file.filename:
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                file.save(save_path)
                bg_image_path = f"uploads/{filename}"
            else:
                error = "背景图只允许上传 png/jpg/jpeg/gif 格式。"
                return render_template("new_post.html", error=error, title=title, body=body)

        post = Post(title=title, body=body, bg_image=bg_image_path)
        db.session.add(post)
        db.session.commit()
        return redirect(url_for("post_detail", post_id=post.id))

    return render_template("new_post.html")



@app.route("/post/<int:post_id>/edit", methods=["GET", "POST"])
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()

        if not title or not body:
            error = "标题和内容都不能为空。"
            return render_template("edit_post.html", error=error, post=post)

        post.title = title
        post.body = body

        # 如果上传了新背景图，就替换
        file = request.files.get("bg_image")
        if file and file.filename:
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                file.save(save_path)
                post.bg_image = f"uploads/{filename}"
            else:
                error = "背景图只允许上传 png/jpg/jpeg/gif 格式。"
                return render_template("edit_post.html", error=error, post=post)

        db.session.commit()
        return redirect(url_for("post_detail", post_id=post.id))

    return render_template("edit_post.html", post=post)


# ===== 路由：封面设置 =====

@app.route("/admin/appearance", methods=["GET", "POST"])
def edit_appearance():
    """修改封面标题、副标题、封面图片"""
    config = SiteConfig.query.first()

    if request.method == "POST":
        config.cover_title = request.form.get("cover_title", "").strip() or "我的博客"
        config.cover_subtitle = request.form.get("cover_subtitle", "").strip()

        file = request.files.get("cover_image")
        if file and file.filename:
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                file.save(save_path)
                # 存相对路径，方便通过 url_for('static', filename=...) 引用
                config.cover_image = f"uploads/{filename}"
            else:
                error = "只允许上传图片文件（png, jpg, jpeg, gif）。"
                return render_template("edit_appearance.html", config=config, error=error)

        db.session.commit()
        return redirect(url_for("index"))

    return render_template("edit_appearance.html", config=config)


# ===== 路由：调整文章顺序 =====

@app.route("/admin/posts/order", methods=["GET", "POST"])
def reorder_posts():
    """
    通过一个简单表单调整 sort_order：
    数字越小，排在越前面。
    """
    if request.method == "POST":
        posts = Post.query.all()
        for post in posts:
            field_name = f"order_{post.id}"
            value = request.form.get(field_name)
            if value and value.strip().lstrip("-").isdigit():
                post.sort_order = int(value.strip())
        db.session.commit()
        return redirect(url_for("index"))

    posts = Post.query.order_by(Post.sort_order.asc(), Post.created_at.desc()).all()
    return render_template("reorder_posts.html", posts=posts)


# ===== 程序入口：建表 + 初始数据 =====

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        # 如果还没有站点配置，就建一条
        if SiteConfig.query.count() == 0:
            db.session.add(SiteConfig())

        # 如果还没有文章，塞几篇示例文章
        if Post.query.count() == 0:
            sample_posts = [
                Post(title="第一篇博文", body="欢迎来到我的 Python 博客！"),
                Post(title="第二篇博文", body="用 Flask + SQLite 做一个简单博客。"),
                Post(title="第三篇博文", body="这些文章都保存在数据库里，你可以修改、调整顺序。"),
            ]
            db.session.add_all(sample_posts)

        db.session.commit()

    app.run(debug=True)

