package com.nicholaston.fieldnotes;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;
import android.window.OnBackInvokedDispatcher;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private WebView webView;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(getColor(R.color.fieldnotes_dark));
        webView = new WebView(this);
        root.addView(webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        Ui.edgeToEdge(this, root);
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        webView.addJavascriptInterface(new Bridge(), "FieldnotesAndroid");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return asset(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return navigate(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return navigate(Uri.parse(url));
            }
        });

        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
        if (state == null) webView.loadUrl(AssetPaths.HOME);
        else webView.restoreState(state);
    }

    private WebResourceResponse asset(Uri uri) {
        if (!AssetPaths.isApp(uri)) return null;
        String path = AssetPaths.fromUri(uri);
        if (path == null) return missing("Invalid bundled path.");
        try {
            String mime = AssetPaths.mime(path);
            String encoding = mime.startsWith("text/") || mime.equals("application/javascript") || mime.equals("image/svg+xml") ? "UTF-8" : null;
            WebResourceResponse response = new WebResourceResponse(mime, encoding, getAssets().open(path));
            response.setStatusCodeAndReasonPhrase(200, "OK");
            response.setResponseHeaders(java.util.Collections.singletonMap("Cache-Control", "no-store"));
            return response;
        } catch (IOException error) {
            Log.w("Fieldnotes", "Missing bundled asset: " + path, error);
            return missing("Bundled file not found.");
        }
    }

    private WebResourceResponse missing(String reason) {
        WebResourceResponse response = new WebResourceResponse("text/plain", "UTF-8",
                new ByteArrayInputStream(reason.getBytes(StandardCharsets.UTF_8)));
        response.setStatusCodeAndReasonPhrase(404, "Not Found");
        return response;
    }

    private boolean navigate(Uri uri) {
        if (AssetPaths.isApp(uri)) {
            String path = AssetPaths.fromUri(uri);
            if (path == null) return true;
            if (AssetPaths.isPdf(path)) {
                openPdf(path, getString(R.string.pdf_title), page(uri.getFragment()));
                return true;
            }
            return false;
        }
        if (uri != null && ("https".equals(uri.getScheme()) || "http".equals(uri.getScheme())) && uri.getHost() != null) {
            openExternal(uri.toString());
        }
        return true;
    }

    private static int page(String fragment) {
        if (fragment == null || !fragment.matches("page=[0-9]+")) return 1;
        try {
            return Integer.parseInt(fragment.substring(5));
        } catch (NumberFormatException error) {
            return 1;
        }
    }

    private void openPdf(String path, String title, int page) {
        if (!AssetPaths.isPdf(path)) {
            Toast.makeText(this, R.string.pdf_open_error, Toast.LENGTH_SHORT).show();
            return;
        }
        Intent intent = new Intent(this, PdfActivity.class);
        intent.putExtra(PdfActivity.PATH, path);
        intent.putExtra(PdfActivity.TITLE, title);
        intent.putExtra(PdfActivity.PAGE, page);
        startActivity(intent);
    }

    private void openExternal(String url) {
        Uri uri = Uri.parse(url);
        if (!"https".equals(uri.getScheme()) && !"http".equals(uri.getScheme())) return;
        if (uri.getHost() == null) return;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException error) {
            Toast.makeText(this, R.string.no_browser, Toast.LENGTH_LONG).show();
        }
    }

    private void handleBack() {
        if (webView == null) {
            finish();
            return;
        }
        WebView current = webView;
        current.evaluateJavascript("typeof window.FieldnotesHandleBack === 'function' && window.FieldnotesHandleBack()", value -> {
            if ("true".equals(value)) return;
            if (webView == null) return;
            if (webView.canGoBack()) webView.goBack();
            else finish();
        });
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (Build.VERSION.SDK_INT < 33) handleBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        if (webView != null) webView.saveState(state);
        super.onSaveInstanceState(state);
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.stopLoading();
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private final class Bridge {
        @JavascriptInterface
        public void openPdf(String path, String title, int page) {
            runOnUiThread(() -> MainActivity.this.openPdf(path, title, page));
        }

        @JavascriptInterface
        public void openExternal(String url) {
            runOnUiThread(() -> MainActivity.this.openExternal(url));
        }
    }
}
