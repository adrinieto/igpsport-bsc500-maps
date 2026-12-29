import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.mapsforge.core.model.BoundingBox;
import org.mapsforge.core.model.Tag;
import org.mapsforge.core.model.Tile;
import org.mapsforge.map.datastore.MapReadResult;
import org.mapsforge.map.datastore.Way;
import org.mapsforge.map.reader.MapFile;
import org.mapsforge.map.reader.header.MapFileInfo;

/**
 * Validate a Mapsforge .map and report per-tile load.
 *
 * Load metric used by the iGPSPORT V3 tile-budget experiments:
 *     score = records (ways + POIs) + points / 50
 * where "points" are all coordinates stored in the ways of a tile.
 *
 * Usage:
 *   java -cp ... ValidateMap file.map [--tags] [--tile x,y]
 */
public final class ValidateMap {
    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: ValidateMap <file.map> [--tags] [--tile x,y]");
            System.exit(2);
        }
        boolean printTags = false;
        int focusX = -1, focusY = -1;
        for (int i = 1; i < args.length; i++) {
            if (args[i].equals("--tags")) printTags = true;
            if (args[i].equals("--tile") && i + 1 < args.length) {
                String[] p = args[++i].split(",");
                focusX = Integer.parseInt(p[0]);
                focusY = Integer.parseInt(p[1]);
            }
        }

        MapFile mapFile = new MapFile(new File(args[0]));
        MapFileInfo info = mapFile.getMapFileInfo();
        BoundingBox box = info.boundingBox;
        System.out.println("fileVersion=" + info.fileVersion);
        System.out.println("fileSize=" + info.fileSize);
        System.out.println("createdBy=" + info.createdBy);
        System.out.println("zoomLevelMin=" + info.zoomLevelMin + " zoomLevelMax=" + info.zoomLevelMax);
        System.out.println("boundingBox=" + box);
        System.out.println("wayTags=" + info.wayTags.length + " poiTags=" + info.poiTags.length);
        if (printTags) {
            for (Tag tag : info.wayTags) System.out.println("  wayTag " + tag.key + "=" + tag.value);
        }

        Map<String, Integer> relevant = new TreeMap<>();
        for (byte zoom = info.zoomLevelMin; zoom <= info.zoomLevelMax; zoom++) {
            int n = 1 << zoom;
            int x0 = (int) Math.floor((box.minLongitude + 180.0) / 360.0 * n);
            int x1 = (int) Math.floor((box.maxLongitude + 180.0) / 360.0 * n);
            int y0 = latToTile(box.maxLatitude, n);
            int y1 = latToTile(box.minLatitude, n);
            int tiles = 0, withData = 0, waysTotal = 0, poisTotal = 0, maxWays = 0;
            int overRecords = 0, overScore = 0;
            double maxScore = 0;
            List<double[]> scoreTiles = new ArrayList<>();

            for (int x = x0; x <= x1; x++) {
                for (int y = y0; y <= y1; y++) {
                    tiles++;
                    MapReadResult result = mapFile.readMapData(new Tile(x, y, zoom, 400));
                    int w = result.ways.size();
                    int p = result.pois.size();
                    waysTotal += w;
                    poisTotal += p;
                    if (w + p > 0) withData++;
                    if (w > maxWays) maxWays = w;

                    int points = 0;
                    for (Way way : result.ways) {
                        for (org.mapsforge.core.model.LatLong[] seg : way.latLongs) points += seg.length;
                        for (Tag tag : way.tags) {
                            if (tag.key.equals("waterway") || tag.key.equals("natural")
                                    || tag.key.equals("landuse") || tag.key.equals("leisure")
                                    || tag.key.equals("railway")) {
                                relevant.merge(tag.key + "=" + tag.value, 1, Integer::sum);
                            }
                        }
                    }
                    double score = (w + p) + points / 50.0;
                    if (score > maxScore) maxScore = score;
                    if (w + p > 2300) overRecords++;
                    if (score > 2300) overScore++;
                    scoreTiles.add(new double[]{score, x, y, w + p, points});
                    if (zoom == 14 && x == focusX && y == focusY) {
                        System.out.printf("focusTile z%d x=%d y=%d records=%d points=%d score=%.1f%n",
                                zoom, x, y, w + p, points, score);
                    }
                }
            }
            System.out.printf("zoom=%d grid=%dx%d tiles=%d withData=%d ways=%d pois=%d "
                            + "maxWaysInTile=%d maxScore=%.1f overRecords2300=%d overScore2300=%d%n",
                    zoom, x1 - x0 + 1, y1 - y0 + 1, tiles, withData, waysTotal, poisTotal,
                    maxWays, maxScore, overRecords, overScore);
            scoreTiles.sort((a, b) -> Double.compare(b[0], a[0]));
            StringBuilder top = new StringBuilder();
            for (int i = 0; i < Math.min(5, scoreTiles.size()); i++) {
                double[] s = scoreTiles.get(i);
                if (s[0] <= 0) continue;
                top.append(String.format(" [score=%.0f x=%.0f y=%.0f ways=%.0f pts=%.0f]",
                        s[0], s[1], s[2], s[3], s[4]));
            }
            System.out.println("  topScores:" + top);
        }
        System.out.println("relevantTags=" + relevant);
        mapFile.close();
    }

    private static int latToTile(double lat, int n) {
        double rad = Math.toRadians(lat);
        return (int) Math.floor((1.0 - Math.log(Math.tan(rad) + 1.0 / Math.cos(rad)) / Math.PI) / 2.0 * n);
    }
}
