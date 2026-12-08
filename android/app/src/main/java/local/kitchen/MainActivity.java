package local.kitchen;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

public class MainActivity extends Activity {
    static final String LOCAL = "kitchen.local";
    // the Pi's Tailscale (MagicDNS) name
    // shortcut: assumes the Pi is called "kitchen" in Tailscale; if not, put its name from `tailscale status` here
    static final String AWAY = "kitchen";
    static final int TRIES = 12;   // ~20 seconds for Tailscale to connect

    WebView web;
    String host = LOCAL;
    String path = "/";
    byte[] post;   // a shared link waiting to be sent, so a retry sends it again
    int tries;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (LOCAL.equals(u.getHost()) || AWAY.equals(u.getHost())) return false;
                // recipe sites etc. go to the normal browser
                startActivity(new Intent(Intent.ACTION_VIEW, u));
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                // the server answers a send by redirecting to the phone page; a failed send stays on /api/send
                if (url.startsWith("http") && !url.contains("/api/send")) post = null;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (!req.isForMainFrame()) return;
                if (post == null) path = req.getUrl().getEncodedPath() + (req.getUrl().getEncodedQuery() == null ? "" : "?" + req.getUrl().getEncodedQuery());
                if (host.equals(LOCAL)) {
                    // not on the home Wi-Fi: switch Tailscale on and go through it
                    host = AWAY;
                    tries = 0;
                    startTailscale();
                    view.loadData("<p style='font:18px sans-serif;padding:24px'>Not on home Wi-Fi, connecting through Tailscale…</p>", "text/html", "utf-8");
                } else if (++tries >= TRIES) {
                    Toast.makeText(MainActivity.this, "Can't reach the kitchen. Is Tailscale set up on this phone and the Pi?", Toast.LENGTH_LONG).show();
                    return;
                }
                view.postDelayed(MainActivity.this::go, 1500);
            }
        });
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xff4f6e3f);   // theme green behind the status and nav bars, so their white icons show
        root.addView(web);
        if (Build.VERSION.SDK_INT >= 30) {
            // Android 15 draws apps under the system bars: keep the page (and the keyboard) clear of them
            root.setOnApplyWindowInsetsListener((v, in) -> {
                Insets b = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                v.setPadding(b.left, b.top, b.right, b.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        setContentView(root);
        if (saved != null) web.restoreState(saved);
        else open(getIntent());
    }

    void startTailscale() {
        Intent i = new Intent("com.tailscale.ipn.CONNECT_VPN");
        i.setClassName("com.tailscale.ipn", "com.tailscale.ipn.IPNReceiver");
        sendBroadcast(i);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        open(intent);
    }

    void open(Intent intent) {
        host = LOCAL;   // always try home Wi-Fi first
        tries = 0;
        path = "/";
        post = null;
        String shared = intent.getStringExtra(Intent.EXTRA_TEXT);
        Uri u = intent.getData();
        if (Intent.ACTION_SEND.equals(intent.getAction()) && shared != null) {
            // same form post as the phone page; the server finds the link in the text and shows the result
            path = "/api/send";
            post = ("text=" + Uri.encode(shared)).getBytes();
        } else if (u != null && LOCAL.equals(u.getHost())) {
            path = u.getEncodedPath() + (u.getEncodedQuery() == null ? "" : "?" + u.getEncodedQuery());
        }
        go();
    }

    void go() {
        String url = "http://" + host + path;
        if (post != null) web.postUrl(url, post);
        else web.loadUrl(url);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
