module.exports = RED => {
    const socket = require("../connection").socket;
    const ConnectionHelper = require("../connectionHelper");
    const EventPubSub = require('node-red-contrib-base/eventPubSub');
    const got = require("got");
    let lastReset = 0;

    const urlCache = {};
    const events = new EventPubSub();
    const VIDEO_EXTENSIONS = /\.(mp4|webm|ogg|mov|avi|mkv|gif)$/i;
    const HTTP_TIMEOUT = 5000;

    function resetNodeState(ch) {
        if (lastReset + 100 > Date.now()) {
            return;
        }

        lastReset = Date.now();
        ch.emit(null, "/robot/tablet/clear");
        ch.node.status({});
    }

    function ShowVideoNode(config) {
        RED.nodes.createNode(this, config);
        const node = this;
        node.path = "/robot/tablet/video";

        const ch = new ConnectionHelper(socket, node);

        node.on("input", msg => {
            ch.emit(config.url);

            if (socket.connected) {
                node.send(msg);
            }
        });

        ch.socket.on("/robot/tablet/video/error", url => {
            if (url === config.url) {
                node.status({ fill: "red", shape: "dot", text: node.type + ".cantLoadVideo" });
            }
        });

        const resetSubscription = events.subscribe(EventPubSub.RESET_NODE_STATE, async () => {
            resetNodeState(ch);
            node.status({});

            try {
                if (!config.url) {
                    return;
                }

                if (config.url in urlCache && urlCache[config.url] === false) {
                    node.status({ fill: "red", shape: "dot", text: node.type + ".invalidUrl" })
                    return;
                }

                const { headers } = (await got.head(config.url, { timeout: HTTP_TIMEOUT }));
                const contentType = headers["content-type"] || "";
                urlCache[config.url] = contentType.startsWith("video/") || 
                                       VIDEO_EXTENSIONS.test(config.url);

                if (!urlCache[config.url]) {
                    node.status({ fill: "red", shape: "dot", text: node.type + ".invalidUrl" })
                }
            } catch (error) {
                // If HEAD request fails, try to validate by URL extension
                const hasVideoExtension = VIDEO_EXTENSIONS.test(config.url);
                urlCache[config.url] = hasVideoExtension;
                
                if (!hasVideoExtension) {
                    node.status({ fill: "red", shape: "dot", text: node.type + ".invalidUrl" })
                    RED.log.warn(`[ShowVideoNode] Failed to validate video URL: ${config.url}`);
                    RED.log.warn(`[ShowVideoNode] Error: ${error.message}`);
                } else {
                    RED.log.info(`[ShowVideoNode] Validated URL by extension: ${config.url}`);
                }
            }
        });

        node.on("close", () => {
            resetSubscription.unsubscribe();
        });
    }
    RED.nodes.registerType("Show video", ShowVideoNode);
}