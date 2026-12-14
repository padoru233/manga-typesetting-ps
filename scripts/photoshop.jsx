function manga(id, path, job) {
    if (!app.documents.length) {
        if (job) throw Error("No active document");
        return app.version + " | documents=0";
    }
    var d = app.activeDocument, c = charIDToTypeID, s = stringIDToTypeID;
    function guard() {
        var current = app.activeDocument;
        if (current.id !== id || current.fullName.fsName !== File(path).fsName || !/\.psd$/i.test(path))
            throw Error("Target PSD changed");
    }
    function bounds(l) {
        var b = l.bounds;
        return [b[0].as("px"),b[1].as("px"),b[2].as("px"),b[3].as("px")];
    }
    if (!job) {
        var name = "(unsaved)", a = [app.version,d.id];
        try { name = d.fullName.fsName; } catch (e) {}
        a.push(name,d.saved,d.width.as("px"),d.height.as("px"),d.resolution,d.activeLayer.id);
        for (var i=0; i<d.layers.length; i++) {
            var l = d.layers[i];
            a.push([l.id,l.name,l.visible,bounds(l)].join("\t"));
        }
        return a.join("\n");
    }
    guard();
    function layer(n) {
        for (var i=0; i<d.layers.length; i++) if (d.layers[i].id === n) return d.layers[i];
        throw Error("Missing top-level layer " + n);
    }
    // Hide only on a temporary duplicate. Rectangles are native [L,T,R,B].
    function preview(prefix, hide, rects, visiblePrefix) {
        guard();
        var indices = [], files = [];
        for (var i=0; i<hide.length; i++) {
            layer(hide[i]);
            for (var j=0; j<d.layers.length; j++)
                if (d.layers[j].id === hide[i]) indices.push(j);
        }
        var t = d.duplicate();
        function exportCrops(output) {
            t.flatten();
            var state = t.activeHistoryState;
            for (var k=0; k<rects.length; k++) {
                var r = rects[k], file = File(output+"-"+k+".png");
                if (r) {
                    if (!(r[0]>=0 && r[1]>=0 && r[2]>r[0] && r[3]>r[1] &&
                          r[2]<=t.width.as("px") && r[3]<=t.height.as("px"))) throw Error("Bad crop");
                    t.crop(r);
                }
                t.saveAs(file,new PNGSaveOptions(),true);
                files.push(file.fsName);
                if (r) t.activeHistoryState = state;
            }
        }
        try {
            if (visiblePrefix) {
                if (visiblePrefix === prefix) throw Error("Use different preview prefixes");
                var original = t.activeHistoryState;
                exportCrops(visiblePrefix);
                t.activeHistoryState = original;
            }
            for (var h=0; h<indices.length; h++) t.layers[indices[h]].visible = false;
            exportCrops(prefix);
            return files.join("\n");
        } finally { t.close(SaveOptions.DONOTSAVECHANGES); }
    }
    function maskFromAlpha() {
        var a = new ActionDescriptor(), r = new ActionReference(), q = new ActionReference();
        r.putProperty(c("Chnl"),c("fsel"));
        q.putEnumerated(c("Chnl"),c("Chnl"),c("Trsp"));
        a.putReference(c("null"),r);
        a.putReference(c("T   "),q);
        executeAction(c("setd"),a,DialogModes.NO);
        a = new ActionDescriptor();
        a.putClass(c("Nw  "),c("Chnl"));
        r = new ActionReference();
        r.putEnumerated(c("Chnl"),c("Chnl"),c("Msk "));
        a.putReference(c("At  "),r);
        a.putEnumerated(c("Usng"),c("UsrM"),c("RvlS"));
        executeAction(c("Mk  "),a,DialogModes.NO);
        d.selection.deselect();
    }
    // Read PNG dimensions and pixel density before changing the active layer.
    function checkPatch(file, box) {
        function uint(bytes, i) {
            return ((bytes.charCodeAt(i)*256+bytes.charCodeAt(i+1))*256+
                    bytes.charCodeAt(i+2))*256+bytes.charCodeAt(i+3);
        }
        if (!file.open("r")) throw Error("Cannot read patch");
        try {
            file.encoding = "BINARY";
            if (file.read(8) !== "\x89PNG\r\n\x1a\n") throw Error("Expected PNG patch");
            var width = box[2]-box[0], height = box[3]-box[1];
            if (width <= 0 || height <= 0 || box[0]<0 || box[1]<0 ||
                box[2]>d.width.as("px") || box[3]>d.height.as("px")) throw Error("Patch outside PSD");
            while (!file.eof) {
                var chunk = file.read(8), size = uint(chunk,0), type = chunk.substr(4);
                if (type === "IHDR") {
                    var header = file.read(13);
                    if (size !== 13 || uint(header,0)<width || uint(header,4)<height ||
                        uint(header,0)>d.width.as("px") || uint(header,4)>d.height.as("px"))
                        throw Error("Check native patch dimensions");
                    size = 0;
                } else if (type === "pHYs" && size === 9) {
                    var p = file.read(9);
                    if (p.charCodeAt(8) === 1 && Math.abs(uint(p,0)*.0254-d.resolution)<.05 &&
                        Math.abs(uint(p,4)*.0254-d.resolution)<.05) return;
                    break;
                } else if (type === "IDAT" || type === "IEND") break;
                if (!file.seek(size+4,1)) break;
            }
            throw Error("Missing or mismatched PNG resolution; run patch.py with PSD --ppi");
        } finally { file.close(); }
    }
    function place(file, baseId, name, box) {
        guard();
        var base = layer(baseId), before = d.activeHistoryState;
        if (!base.visible || base.typename !== "ArtLayer" || base.kind !== LayerKind.NORMAL ||
            /^bg\s*拷贝$/i.test(base.name) || !File(file).exists) throw Error("Invalid base or patch");
        for (var i=0; i<d.layers.length; i++)
            if (d.layers[i].name === name) throw Error("Repair already exists");
        checkPatch(File(file), box);
        try {
            d.activeLayer = base;
            var a = new ActionDescriptor();
            a.putPath(c("null"),File(file));
            executeAction(c("Plc "),a,DialogModes.NO);
            var l = d.activeLayer;
            if (l.id === baseId || l.kind !== LayerKind.SMARTOBJECT) throw Error("Place failed");
            l.rasterize(RasterizeType.ENTIRELAYER);
            l.name = name;
            var b = bounds(l);
            if (b[2]-b[0] !== box[2]-box[0] || b[3]-b[1] !== box[3]-box[1])
                throw Error("Patch size mismatch " + b);
            if (b[0] !== box[0] || b[1] !== box[1]) l.translate(box[0]-b[0],box[1]-b[1]);
            maskFromAlpha();
            var ref = new ActionReference();
            ref.putIdentifier(c("Lyr "),l.id);
            if (!executeActionGet(ref).getBoolean(s("hasUserMask")) || bounds(l).join() !== box.join())
                throw Error("Check mask or alignment");
            return [l.id,bounds(l)].join("\t");
        } catch (e) { guard(); d.activeHistoryState = before; throw e; }
    }
    function textSnapshot() {
        var rows = [];
        function walk(parent, prefix) {
            for (var i=0; i<parent.layers.length; i++) {
                var l = parent.layers[i], key = prefix + "/" + l.id;
                if (l.typename === "LayerSet") walk(l,key);
                else if (l.kind === LayerKind.TEXT)
                    rows.push(key + "=" + encodeURIComponent(l.textItem.contents.replace(/[\r\n]/g,"")));
            }
        }
        walk(d,"");
        return rows.sort().join("\n");
    }
    function layout(edit) {
        guard();
        var original = textSnapshot(), before = d.activeHistoryState;
        try {
            var result = edit();
            guard();
            if (textSnapshot() !== original) throw Error("Text or group changed");
            return result;
        } catch (e) { guard(); d.activeHistoryState = before; throw e; }
    }
    function save() {
        guard();
        d.save();
        if (!d.saved || !d.fullName.exists) throw Error("Save not confirmed");
        return d.fullName.fsName;
    }
    var units = app.preferences.rulerUnits, dialogs = app.displayDialogs;
    try {
        app.preferences.rulerUnits = Units.PIXELS;
        app.displayDialogs = DialogModes.NO;
        return job(d,guard,layer,preview,place,save,layout);
    } finally {
        app.preferences.rulerUnits = units;
        app.displayDialogs = dialogs;
    }
}
