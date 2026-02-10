from flask import Flask, render_template, request, redirect, session, url_for
import boto3
from datetime import datetime
from werkzeug.utils import secure_filename
from boto3.dynamodb.conditions import Key
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "atOhZDt/xG9GF2DfXenHlrH7pWlhsbylbsetoGha"

# ------------------ AWS CONFIG ------------------

AWS_REGION = "eu-north-1"
S3_BUCKET = "mini-drive-priyanka"

s3 = boto3.client("s3", region_name=AWS_REGION)
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)

users_table = dynamodb.Table("mini_drive_users")
files_table = dynamodb.Table("mini_drive_files")

# ------------------ LOGIN ------------------

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        response = users_table.get_item(
    Key={
        "user_id": email,
        "email": email
    }
)

        user = response.get("Item")

        if user and check_password_hash(user["password"], password):
            session["user"] = email
            return redirect(url_for("dashboard"))

        return render_template("index.html", error="Invalid credentials")

    return render_template("index.html")


# ------------------ REGISTER ------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        if not email or not password:
            return render_template("register.html", error="All fields required")

        try:
           users_table.put_item(
    Item={
        "user_id": email,   # duplicate value
        "email": email,
        "password": generate_password_hash(password)
    }
)


        except Exception:
            return render_template("register.html", error="User already exists")

        return redirect(url_for("login"))

    return render_template("register.html")

# ------------------ LOGOUT ------------------

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

# ------------------ DASHBOARD ------------------

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    response = files_table.query(
        KeyConditionExpression=Key("user_email").eq(session["user"])
    )

    files = response.get("Items", [])
    return render_template("dashboard.html", files=files)

# ------------------ FILE UPLOAD ------------------

@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session:
        return redirect(url_for("login"))

    file = request.files.get("file")
    if not file or file.filename == "":
        return redirect(url_for("dashboard"))

    filename = secure_filename(file.filename)

    s3.upload_fileobj(file, S3_BUCKET, filename)

    files_table.put_item(
        Item={
            "user_email": session["user"],
            "file_name": filename,
            "uploaded_at": datetime.utcnow().isoformat()
        }
    )

    return redirect(url_for("dashboard"))

# ------------------ DOWNLOAD ------------------

@app.route("/download/<filename>")
def download(filename):
    if "user" not in session:
        return redirect(url_for("login"))

    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": S3_BUCKET, "Key": filename},
        ExpiresIn=3600
    )

    return redirect(url)

# ------------------ DELETE ------------------

@app.route("/delete/<filename>")
def delete(filename):
    if "user" not in session:
        return redirect(url_for("login"))

    s3.delete_object(Bucket=S3_BUCKET, Key=filename)

    files_table.delete_item(
        Key={
            "user_email": session["user"],
            "file_name": filename
        }
    )

    return redirect(url_for("dashboard"))

# ------------------ RUN ------------------

if __name__ == "__main__":
    app.run(debug=True)
