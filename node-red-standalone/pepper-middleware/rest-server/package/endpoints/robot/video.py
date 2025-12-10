import logging
import urllib.parse

from flask import request, Response
from flask_socketio import emit

from ...server import app, socketio
from ...pepper.connection import tablet
from ...config import FLASK_IP, FLASK_PORT
from ...decorator import log

logger = logging.getLogger(__name__)

@socketio.on("/robot/tablet/video")
@app.route("/robot/tablet/video", methods=["POST"])
@log("/robot/tablet/video")
def show_video(url=None):
    if not url:
        url = request.get_json(force=True, silent=True)["url"]

    video_url = urllib.parse.quote(str(url))
    
    # Create a URL to our video player page
    page_url = "http://{}:{}/video?url={}".format(FLASK_IP, FLASK_PORT, video_url)
    result = tablet.loadUrl(page_url, _async=True)

    if not result:
        logger.warning("Could not load video page for URL: {}".format(url))
        with app.test_request_context():
            emit("/robot/tablet/video/error", url, broadcast=True, namespace="/")
        return Response(status=400)

    tablet.showWebview()

    return Response(status=200)
