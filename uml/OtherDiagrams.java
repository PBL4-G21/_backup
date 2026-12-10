import com.change_vision.jude.api.inf.editor.*;
import com.change_vision.jude.api.inf.model.*;
import com.change_vision.jude.api.inf.presentation.*;
import com.change_vision.jude.api.inf.project.ProjectAccessor;
import java.awt.geom.Point2D;
import java.util.*;

/** Use case, activity, sequence, communication and deployment diagrams. */
class OtherDiagrams {
    static ProjectAccessor pa;
    static IModel root;
    static BasicModelEditor ed;
    static final Map<String, INodePresentation> n = new HashMap<>();

    static void build(ProjectAccessor p, IModel r) throws Exception {
        pa = p; root = r;
        ed = ModelEditorFactory.getBasicModelEditor();
        useCase(); showPicture(); playVideo(); sequence(); communication(); deployment();
    }

    static Point2D at(double x, double y) { return new Point2D.Double(x, y); }

    /** Moves a box so that its middle is at (x, y). */
    static void centre(INodePresentation q, double x, double y) throws Exception {
        q.setLocation(at(x - q.getWidth() / 2, y - q.getHeight() / 2));
    }

    static double cx(INodePresentation q) { return q.getLocation().getX() + q.getWidth() / 2; }
    static double cy(INodePresentation q) { return q.getLocation().getY() + q.getHeight() / 2; }

    // ----- use case -----

    static void useCase() throws Exception {
        UseCaseModelEditor um = ModelEditorFactory.getUseCaseModelEditor();
        UseCaseDiagramEditor d = pa.getDiagramEditorFactory().getUseCaseDiagramEditor();
        IPackage pk = ed.createPackage(root, "use_cases");
        d.createUseCaseDiagram(root, "UseCase");
        d.createRect(at(230, 30), 760, 670);
        d.createText("Two-projector stitching system (Mac A + Mac B)", at(440, 40));
        // Both Macs are inside the system; the projectors are outside devices.
        IClass op = um.createActor(pk, "Operator");
        INodePresentation pOp = d.createNodePresentation(op, at(60, 330));
        IClass[] proj = {um.createActor(pk, "Left projector"), um.createActor(pk, "Right projector")};
        INodePresentation[] pProj = {d.createNodePresentation(proj[0], at(1070, 190)), d.createNodePresentation(proj[1], at(1070, 350))};
        Object[][] cases = {{"prev", "Preview the result on one screen", 420, 110}, {"exp", "Export one video per side", 420, 180},
            {"align", "Align projectors with test pattern", 420, 250}, {"pic", "Show a picture", 420, 330}, {"adj", "Adjust the blend while running", 420, 410},
            {"vid", "Play a video", 420, 490}, {"key", "Correct keystone", 420, 570}, {"setup", "Enter room measurements", 420, 645},
            {"blend", "Blend the overlap", 820, 140}, {"show", "Show each half on its projector", 820, 300}, {"sync", "Sync video on two Macs", 820, 490}};
        Map<String, IUseCase> u = new HashMap<>();
        Map<String, INodePresentation> pu = new HashMap<>();
        for (Object[] c : cases) {
            IUseCase x = um.createUseCase(pk, (String) c[1]);
            INodePresentation q = d.createNodePresentation(x, at(300, 100));
            centre(q, (int) c[2] + 20, (int) c[3]);
            u.put((String) c[0], x); pu.put((String) c[0], q);
        }
        for (String k : List.of("prev", "exp", "align", "pic", "adj", "vid", "key", "setup"))
        {
            ILinkPresentation l = d.createLinkPresentation(ed.createAssociation(op, u.get(k), "", "", ""), pOp, pu.get(k));
            // End at the left tip of the oval, so that no line runs through another oval.
            Point2D[] pts = {at(pOp.getLocation().getX() + pOp.getWidth(), cy(pOp)), at(pu.get(k).getLocation().getX(), cy(pu.get(k)))};
            l.setAllPoints(l.getSource() == pOp ? pts : new Point2D[] {pts[1], pts[0]});
        }
        for (int i = 0; i < 2; i++)
            d.createLinkPresentation(ed.createAssociation(u.get("show"), proj[i], "", "", ""), pu.get("show"), pProj[i]);
        for (String k : List.of("align", "pic", "vid")) include(um, d, u, pu, k, "show");
        for (String k : List.of("show", "prev", "exp")) include(um, d, u, pu, k, "blend");
        extend(um, d, u, pu, "sync", "vid"); // only needed when two Macs play a video
        extend(um, d, u, pu, "adj", "pic");
        extend(um, d, u, pu, "adj", "vid");
    }

    static void extend(UseCaseModelEditor um, UseCaseDiagramEditor d, Map<String, IUseCase> u, Map<String, INodePresentation> pu, String a, String b) throws Exception {
        IExtend e = um.createExtend(u.get(a), u.get(b), "");
        if (e.getExtendedCase() != u.get(b)) { ed.delete(e); e = um.createExtend(u.get(b), u.get(a), ""); }
        link(d, e, pu.get(a), pu.get(b));
    }

    static void include(UseCaseModelEditor um, UseCaseDiagramEditor d, Map<String, IUseCase> u, Map<String, INodePresentation> pu, String a, String b) throws Exception {
        IInclude i = um.createInclude(u.get(a), u.get(b), "");
        if (i.getAddition() != u.get(b)) { ed.delete(i); i = um.createInclude(u.get(b), u.get(a), ""); }
        link(d, i, pu.get(a), pu.get(b));
    }

    static void link(StructureDiagramEditor d, IElement e, INodePresentation a, INodePresentation b) throws Exception {
        try { d.createLinkPresentation(e, a, b); } catch (Exception x) { d.createLinkPresentation(e, b, a); }
    }

    // ----- activities -----

    static ActivityDiagramEditor ad;

    static void act(String id, String text, double x, double y) throws Exception {
        INodePresentation q = switch (text) {
            case "START" -> ad.createInitialNode("start", at(x, y));
            case "END" -> ad.createFinalNode("end", at(x, y));
            case "?" -> ad.createDecisionMergeNode(null, at(x, y));
            case "FORK" -> ad.createForkNode(null, at(x, y), 440, 6);
            case "JOIN" -> ad.createJoinNode(null, at(x, y), 440, 6);
            default -> ad.createAction(text, at(x, y));
        };
        if (text.equals("START") || text.equals("END")) q.setProperty("name_label.visibility", "false");
        centre(q, x, y);
        n.put(id, q);
    }

    /** Arrow from a to b; via = extra corner points x1,y1,x2,y2,... ; sides are found from the first and last corner. */
    static void flow(String a, String b, String guard, double... via) throws Exception {
        INodePresentation f = n.get(a), t = n.get(b);
        ILinkPresentation l = ad.createFlow(f, t);
        if (!guard.isEmpty()) ((IFlow) l.getModel()).setGuard(guard);
        List<Point2D> pts = new ArrayList<>();
        double fx = cx(f), tx = cx(t);
        if (via.length == 0 && f.getHeight() < 15 && f.getWidth() > 300) fx = tx; // straight out of a fork
        if (via.length == 0 && t.getHeight() < 15 && t.getWidth() > 300) tx = fx; // straight into a join
        pts.add(at(fx, cy(f)));
        for (int i = 0; i < via.length; i += 2) pts.add(at(via[i], via[i + 1]));
        pts.add(at(tx, cy(t)));
        // Cut the end points back to the borders.
        pts.set(0, border(f, pts.get(0), pts.get(1)));
        pts.set(pts.size() - 1, border(t, pts.get(pts.size() - 1), pts.get(pts.size() - 2)));
        if (l.getSource() != f) Collections.reverse(pts);
        try { l.setAllPoints(pts.toArray(new Point2D[0])); }
        catch (Exception x) { System.out.println("line not placed: " + a + " -> " + b + " " + pts + Arrays.toString(l.getAllPoints()) + f.getLocation() + f.getWidth() + "x" + f.getHeight()); }
    }

    static Point2D border(INodePresentation q, Point2D c, Point2D to) {
        double dx = to.getX() - c.getX(), dy = to.getY() - c.getY();
        if (Math.abs(dx) < 1) return at(c.getX(), cy(q) + Math.signum(dy) * q.getHeight() / 2);
        return at(cx(q) + Math.signum(dx) * q.getWidth() / 2, c.getY());
    }

    static void showPicture() throws Exception {
        ad = pa.getDiagramEditorFactory().getActivityDiagramEditor();
        ad.createActivityDiagram(root, "Activity_ShowPicture");
        n.clear();
        // One column per Mac: the same program runs on both, without any network link.
        String[] side = {"left", "right"};
        for (int i = 0; i < 2; i++) {
            ad.createRect(at(20 + i * 520, 150), 480, 800);
            ad.createText((i == 0 ? "Mac A" : "Mac B") + ": " + side[i] + " projector", at(40 + i * 520, 160));
        }
        act("s", "START", 520, 60);
        act("fork", "FORK", 520, 120);
        act("join", "JOIN", 520, 990);
        act("e", "END", 520, 1045);
        flow("s", "fork", ""); flow("join", "e", "");
        for (int i = 0; i < 2; i++) {
            double x = 320 + i * 400, out = 110 + i * 820; // the key loop is on the outer side
            act("load" + i, "Load and check the settings", x, 220);
            act("ov" + i, "Calculate the overlap in pixels", x, 285);
            act("mask" + i, "Build the blend masks", x, 350);
            act("read" + i, "Read the picture", x, 415);
            act("m" + i, "?", x, 480);
            act("cut" + i, "Cut out and warp the " + side[i] + " part", x, 550);
            act("mul" + i, "Multiply by the " + side[i] + " mask", x, 620);
            act("show" + i, "Show on the " + side[i] + " projector", x, 690);
            act("key" + i, "Wait for a key", x, 760);
            act("q" + i, "?", x, 835);
            act("chg" + i, "Change the blend", out, 660);
            flow("fork", "load" + i, "");
            String[] order = {"load", "ov", "mask", "read", "m", "cut", "mul", "show", "key", "q"};
            for (int k = 0; k + 1 < order.length; k++) flow(order[k] + i, order[k + 1] + i, "");
            flow("q" + i, "chg" + i, "blend key", out, 835);
            flow("chg" + i, "m" + i, "", out, 480);
            flow("q" + i, "join", "q or Esc");
        }
    }

    static void playVideo() throws Exception {
        ad.createActivityDiagram(root, "Activity_PlayVideo");
        n.clear();
        act("s", "START", 400, 50);
        act("open", "Load the settings and open the video", 400, 110);
        ad.createNote("Both Macs run this program:\nMac A (left projector) is the leader,\nMac B (right projector) is the follower.", at(40, 40));
        act("first", "Show the first frame", 400, 150);
        act("wait", "Wait for the start (key, set time or leader)", 400, 195);
        act("m", "?", 400, 245);
        act("f", "?", 400, 310);
        act("sync", "Get the leader's position and blend settings", 780, 310);
        act("off", "?", 780, 385);
        act("set", "Move own clock to the leader's position", 780, 460);
        act("mf", "?", 400, 530);
        act("idx", "Frame number = clock position x fps", 400, 600);
        act("new", "?", 400, 675);
        act("rd", "Read that frame", 400, 745);
        act("rn", "Cut out, warp and blend this side", 400, 810);
        act("sh", "Show on the projector", 400, 875);
        act("ms", "?", 400, 940);
        act("ld", "?", 400, 1005);
        act("snd", "Send own position to the follower", 780, 1005);
        act("ml", "?", 400, 1080);
        act("keys", "Check the keys", 400, 1140);
        act("stop", "?", 400, 1205);
        act("cl", "Close the video and the windows", 400, 1285);
        act("e", "END", 400, 1350);
        flow("s", "open", ""); flow("open", "first", ""); flow("first", "wait", ""); flow("wait", "m", ""); flow("m", "f", "");
        flow("f", "sync", "follower Mac"); flow("sync", "off", ""); flow("off", "set", "off by more than 1.5 frames");
        flow("off", "mf", "in step", 620, 385, 620, 530); flow("set", "mf", "", 780, 530);
        flow("f", "mf", "leader Mac or one Mac");
        flow("mf", "idx", ""); flow("idx", "new", ""); flow("new", "rd", "new frame");
        flow("new", "ms", "same frame", 180, 675, 180, 940);
        flow("rd", "rn", ""); flow("rn", "sh", ""); flow("sh", "ms", ""); flow("ms", "ld", "");
        flow("ld", "snd", "leader Mac"); flow("snd", "ml", "", 780, 1080); flow("ld", "ml", "not leader"); flow("ml", "keys", ""); flow("keys", "stop", "");
        flow("stop", "m", "keep playing", 60, 1205, 60, 245);
        flow("stop", "cl", "quit key, time limit or leader stopped"); flow("cl", "e", "");
    }

    // ----- sequence -----

    static void sequence() throws Exception {
        SequenceDiagramEditor d = pa.getDiagramEditorFactory().getSequenceDiagramEditor();
        d.createSequenceDiagram(root, "Sequence_VideoSync");
        String[] names = {"Operator", "playerA : VideoPlayer", "sourceA : VideoSource", "pipelineA : Pipeline", "windowA : ProjectorWindow",
            "leader : SyncLeader", "follower : SyncFollower", "playerB : VideoPlayer", "sourceB : VideoSource", "pipelineB : Pipeline", "windowB : ProjectorWindow"};
        INodePresentation[] l = new INodePresentation[names.length];
        double x = 60;
        for (int i = 0; i < names.length; i++) {
            if (names[i].startsWith("playerB")) x += 50; // room for the long return value
            l[i] = d.createLifeline(names[i], x);
            x += Math.max(150, l[i].getWidth() + 45);
        }
        d.createNote("Mac A: left projector", at(l[1].getLocation().getX(), 100));
        d.createNote("Mac B: right projector", at(l[7].getLocation().getX(), 100));
        msg(d, "", "press", "Space", l[0], l[1], 180, true);
        double y = 270;
        msg(d, "frame", "frame_at", "index", l[1], l[2], y, false);
        msg(d, "picture", "render", "frame, LEFT", l[1], l[3], y + 50, false);
        msg(d, "", "show", "picture", l[1], l[4], y + 100, false);
        msg(d, "", "send", "state, position, live", l[1], l[5], y + 150, false);
        msg(d, "", "UDP packet", "position", l[5], l[6], y + 200, true);
        msg(d, "", "UDP packet", "fingerprint", l[6], l[5], y + 250, true);
        msg(d, "", "__follow", "", l[7], l[7], y + 290, false);
        msg(d, "state, position", "leader_state", "", l[7], l[6], y + 355, false);
        msg(d, "frame", "frame_at", "index", l[7], l[8], y + 405, false);
        msg(d, "picture", "render", "frame, RIGHT", l[7], l[9], y + 455, false);
        msg(d, "", "show", "picture", l[7], l[10], y + 505, false);
        double left = l[1].getLocation().getX() - 30, right = l[10].getLocation().getX() + l[10].getWidth() + 30;
        INodePresentation loop = d.createCombinedFragment("", "loop", at(left, 220), right - left, 600);
        ((ICombinedFragment) loop.getModel()).getInteractionOperands()[0].setGuard("until q is pressed");
        msg(d, "", "press", "q", l[0], l[1], 870, true);
        msg(d, "", "close", "position", l[1], l[5], 920, false);
        msg(d, "", "UDP packet", "stopped", l[5], l[6], 970, true);
        msg(d, "stopped", "leader_state", "", l[7], l[6], 1020, false);
        d.createNote("Both Macs loop at the same time, each at its own speed.\nThe position is sent about 10 times a second.", at(left + 10, 1070));
        d.createNote("__follow(): if the clock is off by more than\n1.5 frames, move it to the leader's position.", at(l[7].getLocation().getX(), 1070));
    }

    /** Message "result = name(args)". */
    static void msg(SequenceDiagramEditor d, String result, String name, String args, INodePresentation a, INodePresentation b, double y, boolean async) throws Exception {
        ILinkPresentation l = d.createMessage(name, a, b, y);
        IMessage m = (IMessage) l.getModel();
        if (async) m.setAsynchronous(true);
        if (!args.isEmpty()) m.setArgument(args);
        if (!result.isEmpty()) m.setReturnValueVariable(result);
    }

    // ----- communication (drawn with object boxes, astah's API has no communication editor) -----

    static void communication() throws Exception {
        ClassDiagramEditor d = pa.getDiagramEditorFactory().getClassDiagramEditor();
        d.createClassDiagram(root, "Communication_ShowPicture");
        Object[][] objs = {{"app : StitcherApp", 80, 260}, {"settings : Settings", 520, 80}, {"source : ImageSource", 520, 440},
            {"pipeline : Pipeline", 520, 260}, {"geometry : Geometry", 960, 160}, {"mask : BlendMask", 960, 360}, {"window : ProjectorWindow", 80, 440}};
        INodePresentation[] o = new INodePresentation[objs.length];
        for (int i = 0; i < o.length; i++) {
            String[] w = ((String) objs[i][0]).split(" : ");
            // Objects get their class as text only, so that M+ sees nothing new.
            o[i] = d.createInstanceSpecification(w[0] + " : " + w[1], at((int) objs[i][1], (int) objs[i][2]));
            o[i].setProperty("slot_visibility", "false");
        }
        for (int[] k : new int[][] {{0, 1}, {0, 2}, {0, 3}, {3, 4}, {3, 5}, {0, 6}}) d.createInstanceSpecificationLink(o[k[0]], o[k[1]]);
        Object[][] t = {{"1: load(path) \u2192", 250, 150}, {"2: read() \u2192", 270, 385}, {"3: render(picture, side) \u2192", 300, 255},
            {"3.1: side_transform(size, side) \u2192", 620, 195}, {"3.2: apply(frame) \u2192", 680, 345}, {"4: show(frame) \u2193", 175, 365}};
        d.createNote("The same objects exist on both Macs.\nMac A uses side = left, Mac B uses side = right.", at(80, 60));
        for (Object[] k : t) d.createText((String) k[0], at((int) k[1], (int) k[2]));
    }

    // ----- deployment (drawn with the class editor, astah's API has no deployment editor) -----

    static void deployment() throws Exception {
        ClassDiagramEditor d = pa.getDiagramEditorFactory().getClassDiagramEditor();
        IPackage pk = ed.createPackage(root, "deployment");
        d.createClassDiagram(root, "Deployment");
        INodePresentation[] macs = new INodePresentation[2];
        INode[] mn = new INode[2];
        String[] side = {"left", "right"}, role = {"Mac A", "Mac B"};
        for (int i = 0; i < 2; i++) {
            double x = 60 + i * 560;
            IPackage sub = ed.createPackage(pk, side[i]);
            mn[i] = ed.createNode(sub, role[i]);
            macs[i] = d.createNodePresentation(mn[i], at(x, 60));
            macs[i].setWidth(400); macs[i].setHeight(290);
            INodePresentation main = d.createNodePresentation(ed.createArtifact(sub, "main.py"), macs[i], at(x + 20, 120));
            IComponent c = ed.createComponent(sub, "stitcher");
            INodePresentation st = d.createNodePresentation(c, macs[i], at(x + 220, 115));
            st.setWidth(150);
            d.createNodePresentation(ed.createArtifact(sub, "settings file"), macs[i], at(x + 20, 200));
            d.createNodePresentation(ed.createArtifact(sub, "picture or video"), macs[i], at(x + 220, 200));
            INodePresentation py = d.createNodePresentation(ed.createArtifact(sub, "Python 3.12 + OpenCV"), macs[i], at(x + 20, 280));
            IDependency dep = ed.createDependency(c, (INamedElement) main.getModel(), "");
            link(d, dep, main, st);
            INode pn = ed.createNode(sub, side[i].equals("left") ? "Left projector" : "Right projector");
            INodePresentation pp = d.createNodePresentation(pn, at(x + 120, 470));
            pp.setWidth(150);
            IAssociation as = ed.createAssociation(mn[i], pn, "video cable", "", "");
            d.createLinkPresentation(as, macs[i], pp);
            IAssociation wall = null;
            n.put("p" + i, pp);
        }
        IAssociation net = ed.createAssociation(mn[0], mn[1], "UDP (video only)", "", "");
        d.createLinkPresentation(net, macs[0], macs[1]);
        IPackage room = ed.createPackage(pk, "room");
        INode screen = ed.createNode(room, "Wall screen (pictures overlap)");
        INodePresentation ps = d.createNodePresentation(screen, at(380, 650));
        ps.setWidth(330);
        for (int i = 0; i < 2; i++)
            d.createLinkPresentation(ed.createAssociation((IClass) n.get("p" + i).getModel(), screen, "light", "", ""), n.get("p" + i), ps);
    }
}
