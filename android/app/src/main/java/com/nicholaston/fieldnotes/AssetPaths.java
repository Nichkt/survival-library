package com.nicholaston.fieldnotes;

import android.content.Context;
import android.net.Uri;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

final class AssetPaths {
    static final String HOST = "appassets.androidplatform.net";
    static final String PREFIX = "/assets/";
    static final String HOME = "https://" + HOST + PREFIX + "index.html";

    private AssetPaths() {}

    static boolean isApp(Uri uri) {
        return uri != null && "https".equals(uri.getScheme()) && HOST.equals(uri.getHost());
    }

    static String fromUri(Uri uri) {
        if (!isApp(uri)) return null;
        String path = uri.getPath();
        if (path == null || !path.startsWith(PREFIX)) return null;
        path = path.substring(PREFIX.length());
        return valid(path.isEmpty() ? "index.html" : path) ? (path.isEmpty() ? "index.html" : path) : null;
    }

    static boolean valid(String path) {
        if (path == null || path.isEmpty() || !path.matches("[A-Za-z0-9_./-]+")) return false;
        for (String part : path.split("/")) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")) return false;
        }
        return true;
    }

    static boolean isPdf(String path) {
        return valid(path) && (path.startsWith("documents/") || path.startsWith("resources/"))
                && path.toLowerCase(java.util.Locale.ROOT).endsWith(".pdf");
    }

    static String mime(String path) {
        String lower = path.toLowerCase(java.util.Locale.ROOT);
        if (lower.endsWith(".html")) return "text/html";
        if (lower.endsWith(".js")) return "application/javascript";
        if (lower.endsWith(".css")) return "text/css";
        if (lower.endsWith(".svg")) return "image/svg+xml";
        if (lower.endsWith(".pdf")) return "application/pdf";
        if (lower.endsWith(".txt")) return "text/plain";
        return "application/octet-stream";
    }

    static File copyPdf(Context context, String path) throws IOException {
        if (!isPdf(path)) throw new IOException("Invalid bundled PDF path.");
        File directory = new File(new File(context.getCacheDir(), "fieldnotes-pdfs"), String.valueOf(BuildConfig.VERSION_CODE));
        if (!directory.isDirectory() && !directory.mkdirs()) throw new IOException("Could not create the PDF cache.");
        File target = new File(directory, hash(path) + ".pdf");
        if (target.isFile() && target.length() > 0) return target;
        File temporary = File.createTempFile("pdf-", ".tmp", directory);
        try (InputStream input = context.getAssets().open(path);
             OutputStream output = new FileOutputStream(temporary)) {
            byte[] buffer = new byte[32768];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
        } catch (IOException error) {
            if (!temporary.delete()) temporary.deleteOnExit();
            throw error;
        }
        if (!temporary.renameTo(target)) {
            if (!temporary.delete()) temporary.deleteOnExit();
            if (!target.isFile()) throw new IOException("Could not store the PDF.");
        }
        return target;
    }

    private static String hash(String path) {
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256").digest(path.getBytes(StandardCharsets.UTF_8));
            StringBuilder value = new StringBuilder();
            for (byte item : bytes) value.append(String.format(java.util.Locale.ROOT, "%02x", item & 255));
            return value.toString();
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 is unavailable.", error);
        }
    }
}
