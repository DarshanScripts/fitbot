module.exports = RED => {
    const socket = require("../connection").socket;
    const ConnectionHelper = require("../connectionHelper");
    const EventPubSub = require('node-red-contrib-base/eventPubSub');
    const got = require("got");
    let lastReset = 0;

    const urlCache = {};
    const events = new EventPubSub();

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

        
    }
    RED.nodes.registerType("Show video", ShowVideoNode);
}
