import com.change_vision.jude.api.inf.AstahAPI;
import com.change_vision.jude.api.inf.editor.*;
import com.change_vision.jude.api.inf.model.*;
import com.change_vision.jude.api.inf.presentation.*;
import com.change_vision.jude.api.inf.project.ProjectAccessor;
import java.awt.geom.Point2D;
import java.nio.file.*;
import java.util.*;

/**
 * Builds the project's UML class diagrams as an astah file from model.txt and layout.txt.
 * Usage: BuildClassDiagrams MODEL LAYOUT OUTPUT.asta
 */
public class BuildClassDiagrams {
    static BasicModelEditor ed;
    static ClassDiagramEditor de;
    static final Map<String, IClass> classes = new LinkedHashMap<>();
    static final Map<String, IElement> relations = new HashMap<>();
    static final Map<String, INodePresentation> nodes = new HashMap<>();

    public static void main(String[] a) throws Throwable {
        ProjectAccessor pa = AstahAPI.getAstahAPI().getProjectAccessor();
        pa.create(a[2]);
        IModel root = pa.getProject();
        try {
            TransactionManager.beginTransaction();
            ed = ModelEditorFactory.getBasicModelEditor();
            de = pa.getDiagramEditorFactory().getClassDiagramEditor();
            IPackage pkg = ed.createPackage(root, "stitcher");
            List<String> lines = clean(a[0]);
            // Classes first, so that members can use each other as types.
            for (String l : lines) {
                String[] w = l.split(" ");
                if (w[0].equals("class")) {
                    IClass c = ed.createClass(pkg, w[1]);
                    if (w.length > 2) c.addStereotype(w[2]);
                    classes.put(w[1], c);
                } else if (w[0].equals("enum")) {
                    classes.put(w[1], ed.createEnumeration(pkg, w[1]));
                }
            }
            IClass cur = null;
            for (String l : lines) {
                String[] w = l.split(" ");
                if (w[0].equals("class") || w[0].equals("enum")) cur = classes.get(w[1]);
                else if (w[0].equals("lit")) ed.createEnumerationLiteral((IEnumeration) cur, l.substring(4));
                else if (w[0].equals("rel")) relation(w);
                else member(cur, l);
            }
            OtherDiagrams.build(pa, root); // use case, activity, sequence, communication, deployment
            layout(root, clean(a[1]));
            TransactionManager.endTransaction();
            pa.save();
        } catch (Throwable t) {
            t.printStackTrace(); // astah exits without showing it otherwise
            if (TransactionManager.isInTransaction()) TransactionManager.abortTransaction();
            throw t;
        } finally {
            pa.close();
        }
    }

    static List<String> clean(String file) throws Exception {
        return Files.readAllLines(Path.of(file)).stream().map(String::strip)
            .filter(s -> !s.isEmpty() && !s.startsWith("#")).toList();
    }

    static void member(IClass c, String l) throws Exception {
        boolean st = l.startsWith("static "), der = l.startsWith("derived ");
        if (st || der) l = l.substring(l.indexOf(' ') + 1);
        String vis = l.startsWith("+") ? INamedElement.PUBLIC_VISIBILITY : INamedElement.PRIVATE_VISIBILITY;
        l = l.substring(2);
        int open = l.matches("\\w+\\(.*") ? l.indexOf('(') : -1;
        if (open >= 0) {
            int close = l.lastIndexOf(')');
            IOperation op = ed.createOperation(c, l.substring(0, open), l.substring(close + 1).replace(":", "").strip());
            for (String p : l.substring(open + 1, close).split(", ")) {
                if (p.isBlank()) continue;
                param(op, p);
            }
            op.setVisibility(vis); op.setStatic(st);
        } else {
            String[] v = l.split(" = "), n = v[0].split(" : ");
            IAttribute at = ed.createAttribute(c, n[0], n[1]);
            at.setVisibility(vis); at.setStatic(st); at.setDerived(der);
            if (v.length > 1) at.setInitialValue(v[1]);
        }
    }

    static void param(IOperation op, String p) throws Exception {
        String[] t = p.split(" : ");
        ed.createParameter(op, t[0], t[1]);
    }

    static void relation(String[] w) throws Exception {
        IClass f = classes.get(w[2]), t = classes.get(w[3]);
        IElement e;
        if (w[1].equals("assoc") || w[1].equals("comp")) {
            IAssociation as = ed.createAssociation(f, t, "", "", w[4]);
            IAttribute[] ends = as.getMemberEnds();
            if (w[1].equals("comp")) ends[0].setComposite();
            if (!w[3].equals("Side")) ends[0].setMultiplicityString("1"); // any number of objects share an enum value
            ends[1].setNavigability("Navigable");
            ends[1].setVisibility(INamedElement.PUBLIC_VISIBILITY);
            ends[1].setMultiplicityStrings(new String[][] {w[5].split("\\.\\.")});
            e = as;
        } else {
            IDependency d = ed.createDependency(t, f, "");
            if (d.getClient() != f) throw new IllegalStateException("dependency direction");
            if (w[1].equals("create")) d.addStereotype("create");
            else if (w.length > 4) d.addStereotype(w[4]);
            e = d;
        }
        relations.put(w[2] + ">" + w[3], e);
    }

    static double x(INodePresentation n, double fx) { return n.getLocation().getX() + fx * n.getWidth(); }
    static double y(INodePresentation n, double fy) { return n.getLocation().getY() + fy * n.getHeight(); }

    /** Point on a class border; anchor = side letter + position 0..1, e.g. "b0.25". */
    static Point2D anchor(INodePresentation n, String s) {
        double p = Double.parseDouble(s.substring(1));
        return switch (s.charAt(0)) {
            case 't' -> new Point2D.Double(x(n, p), y(n, 0));
            case 'b' -> new Point2D.Double(x(n, p), y(n, 1));
            case 'l' -> new Point2D.Double(x(n, 0), y(n, p));
            default -> new Point2D.Double(x(n, 1), y(n, p));
        };
    }

    static boolean vertical(String s) { return s.charAt(0) == 't' || s.charAt(0) == 'b'; }

    /** "diagram NAME" / "node C x y [brief]" / "link A B anchorA anchorB [mid]" / "note x y text [| class]" */
    static void layout(IModel root, List<String> lines) throws Throwable {
        for (String l : lines) {
            String[] w = l.split(" ");
            switch (w[0]) {
                case "diagram" -> { de.createClassDiagram(root, w[1]); nodes.clear(); }
                case "node" -> {
                    INodePresentation n = de.createNodePresentation(classes.get(w[1]),
                        w.length > 4 ? new Point2D.Double(40, 40) // moved below, once it is small
                            : new Point2D.Double(Double.parseDouble(w[2]), Double.parseDouble(w[3])));
                    if (w.length > 4) {
                        n.setProperty("attribute_compartment_visibility", "false");
                        n.setProperty("operation_compartment_visibility", "false");
                        if (n.getProperty("enumeration_literal_compartment_visibility") != null)
                            n.setProperty("enumeration_literal_compartment_visibility", "false");
                        n.setWidth(150);
                        n.setLocation(new Point2D.Double(Double.parseDouble(w[2]), Double.parseDouble(w[3])));
                    }
                    nodes.put(w[1], n);
                    System.out.printf("%-16s x %.0f-%.0f  y %.0f-%.0f%n", w[1], x(n, 0), x(n, 1), y(n, 0), y(n, 1));
                }
                case "link" -> {
                    INodePresentation f = nodes.get(w[1]), t = nodes.get(w[2]);
                    IElement e = relations.get(w[1] + ">" + w[2]);
                    if (e == null) throw new IllegalArgumentException(l);
                    // In astah a dependency is drawn supplier -> client; associations first -> second end.
                    boolean dep = e instanceof IDependency;
                    ILinkPresentation lp = dep ? de.createLinkPresentation(e, t, f) : de.createLinkPresentation(e, f, t);
                    if (w.length > 4) {
                        Point2D p = anchor(f, w[3]), q = anchor(t, w[4]);
                        boolean vf = vertical(w[3]), vt = vertical(w[4]);
                        List<Point2D> pts = new ArrayList<>(List.of(p));
                        if (w.length > 5) {
                            double m = Double.parseDouble(w[5]);
                            pts.add(vf ? new Point2D.Double(p.getX(), m) : new Point2D.Double(m, p.getY()));
                            pts.add(vt ? new Point2D.Double(q.getX(), m) : new Point2D.Double(m, q.getY()));
                        } else if (vf != vt) {
                            pts.add(vf ? new Point2D.Double(p.getX(), q.getY()) : new Point2D.Double(q.getX(), p.getY()));
                        } else if (vf) q = new Point2D.Double(p.getX(), q.getY());
                        else q = new Point2D.Double(q.getX(), p.getY());
                        pts.add(q);
                        if (lp.getSource() != f) Collections.reverse(pts);
                        lp.setAllPoints(pts.toArray(new Point2D[0]));
                    }
                }
                case "note" -> {
                    String[] t = l.split(" ", 4);
                    String[] parts = t[3].split(" \\| ");
                    INodePresentation n = de.createNote(parts[0].replace("\\n", "\n"),
                        new Point2D.Double(Double.parseDouble(w[1]), Double.parseDouble(w[2])));
                    for (int i = 1; i < parts.length; i++) de.createNoteAnchor(n, nodes.get(parts[i]));
                }
                default -> throw new IllegalArgumentException(l);
            }
        }
    }
}
