from flask import render_template, request
from ast import literal_eval
import urllib.parse

from ..server import app
from ..decorator import log

@app.route("/tablet")
@log("/tablet")
def get_tablet_page():
    text = literal_eval(request.args.get("text", default="Empty text"))
    return render_template("tablet.html", text=text)

@app.route("/video")
@log("/video")
def get_video_page():
    video_url = urllib.parse.unquote(request.args.get("url", default=""))
    return render_template("video.html", video_url=video_url)
