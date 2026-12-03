"""Adds the Mizan home-screen widget and the mizan://add link to the generated Android project.
Runs in the cloud build right after `npx cap add android`. Safe to run twice."""
import os, re, sys

APP = 'android/app/src/main'
PKG = 'app.mizan.budget'
JAVA = os.path.join(APP, 'java', *PKG.split('.'))
RES = os.path.join(APP, 'res')
if not os.path.isdir(APP):
    sys.exit('android project not found - run "npx cap add android" first')

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)

write(os.path.join(JAVA, 'MainActivity.java'), '''package app.mizan.budget;

import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Bundle;
import androidx.appcompat.app.AppCompatDelegate;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(MizanWidgetPlugin.class);
        registerPlugin(MizanBiometricPlugin.class);
        registerPlugin(MizanDetectPlugin.class);
        SharedPreferences sp = getSharedPreferences("mizan_native", MODE_PRIVATE);
        String mode = sp.getString("theme", "auto");
        MizanWidgetPlugin.applyMode(mode);
        super.onCreate(savedInstanceState);
        try {
            if (getBridge() != null && getBridge().getWebView() != null) {
                getBridge().getWebView().setBackgroundColor(MizanWidgetPlugin.bg(mode, this));
            }
        } catch (Exception e) {
            // the page paints its own background anyway
        }
    }
}
''')

write(os.path.join(JAVA, 'MizanWidgetPlugin.java'), """package app.mizan.budget;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Color;
import androidx.appcompat.app.AppCompatDelegate;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name = "MizanWidget")
public class MizanWidgetPlugin extends Plugin {
    static void applyMode(String mode) {
        if ("dark".equals(mode)) AppCompatDelegate.setDefaultNightMode(AppCompatDelegate.MODE_NIGHT_YES);
        else if ("light".equals(mode)) AppCompatDelegate.setDefaultNightMode(AppCompatDelegate.MODE_NIGHT_NO);
        else AppCompatDelegate.setDefaultNightMode(AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM);
    }

    static int bg(String mode, Context ctx) {
        boolean dark = "dark".equals(mode);
        if ("auto".equals(mode)) {
            int ui = ctx.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
            dark = ui == Configuration.UI_MODE_NIGHT_YES;
        }
        return Color.parseColor(dark ? "#0F1814" : "#F2F8F4");
    }

    @PluginMethod
    public void refresh(PluginCall call) {
        WidgetCommon.refreshAll(getContext());
        call.resolve();
    }

    @PluginMethod
    public void setNightMode(PluginCall call) {
        final String mode = call.getString("mode", "auto");
        SharedPreferences sp = getContext().getSharedPreferences("mizan_native", Context.MODE_PRIVATE);
        sp.edit().putString("theme", mode).apply();
        getActivity().runOnUiThread(new Runnable() {
            @Override
            public void run() {
                try {
                    getBridge().getWebView().setBackgroundColor(bg(mode, getContext()));
                } catch (Exception e) {
                    // ignore
                }
                applyMode(mode);
            }
        });
        call.resolve();
    }
}
""")

write(os.path.join(JAVA, 'MizanBiometricPlugin.java'), """package app.mizan.budget;

import androidx.biometric.BiometricManager;
import androidx.biometric.BiometricPrompt;
import androidx.core.content.ContextCompat;
import androidx.fragment.app.FragmentActivity;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Fingerprint / face check for the optional app lock. The passcode always works as well. */
@CapacitorPlugin(name = "MizanBiometric")
public class MizanBiometricPlugin extends Plugin {
    private static final int AUTH = BiometricManager.Authenticators.BIOMETRIC_WEAK;

    @PluginMethod
    public void available(PluginCall call) {
        JSObject r = new JSObject();
        int s = BiometricManager.from(getContext()).canAuthenticate(AUTH);
        r.put("available", s == BiometricManager.BIOMETRIC_SUCCESS);
        r.put("status", s);
        call.resolve(r);
    }

    @PluginMethod
    public void verify(final PluginCall call) {
        final String title = call.getString("title", "Mizan");
        final String subtitle = call.getString("subtitle", "");
        final String cancel = call.getString("cancel", "Cancel");
        getActivity().runOnUiThread(new Runnable() {
            @Override
            public void run() {
                try {
                    BiometricPrompt prompt = new BiometricPrompt((FragmentActivity) getActivity(),
                        ContextCompat.getMainExecutor(getContext()),
                        new BiometricPrompt.AuthenticationCallback() {
                            @Override
                            public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result) {
                                JSObject o = new JSObject();
                                o.put("ok", true);
                                call.resolve(o);
                            }

                            @Override
                            public void onAuthenticationError(int code, CharSequence msg) {
                                JSObject o = new JSObject();
                                o.put("ok", false);
                                o.put("code", code);
                                o.put("message", String.valueOf(msg));
                                call.resolve(o);
                            }

                            @Override
                            public void onAuthenticationFailed() {
                                // one unrecognised finger: the prompt stays open for another try
                            }
                        });
                    BiometricPrompt.PromptInfo.Builder b = new BiometricPrompt.PromptInfo.Builder()
                        .setTitle(title)
                        .setNegativeButtonText(cancel)
                        .setAllowedAuthenticators(AUTH);
                    if (subtitle.length() > 0) b.setSubtitle(subtitle);
                    prompt.authenticate(b.build());
                } catch (Exception e) {
                    JSObject o = new JSObject();
                    o.put("ok", false);
                    o.put("message", String.valueOf(e.getMessage()));
                    call.resolve(o);
                }
            }
        });
    }
}
""")

write(os.path.join(JAVA, 'MizanNotifListener.java'), """package app.mizan.budget;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Bundle;
import android.os.Parcelable;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Optional "Auto-detect payments" (off until the user turns it on in Mizan AND allows
 * notification access). Keeps only notifications that look like a payment (a number,
 * a currency and a payment word) in a small queue on the phone. The app reads the
 * queue, turns each one into a draft the user confirms, and empties it.
 */
public class MizanNotifListener extends NotificationListenerService {
    static final Object LOCK = new Object();
    static final String PREFS = "mizan_detect";
    private static final int F = Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE;
    private static final Pattern MONEY = Pattern.compile("(EGP|L\\\\.?E|QAR|AED|SAR|INR|Rs\\\\.?|USD|EUR|GBP|KWD|BHD|OMR|JOD|MYR|BDT|Tk|\\\\$|€|£|₹|৳|جنيه|ج\\\\.م|درهم|ريال)", F);
    private static final Pattern WORD = Pattern.compile("(charged|debited|credited|received|sent|paid|purchase|deposited|salary|refund|transfer|instapay|amount|خصم|إيداع|ايداع|شراء|استلام|تحويل|راتب|دفع|المبلغ)", F);
    private static final Pattern DIGIT = Pattern.compile("[0-9٠-٩]");

    private static String str(CharSequence c) { return c == null ? "" : c.toString().trim(); }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        try {
            if (sbn == null || getPackageName().equals(sbn.getPackageName())) return;
            SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
            if (!sp.getBoolean("on", false)) return;
            Notification n = sbn.getNotification();
            if (n == null || n.extras == null) return;
            if ((n.flags & Notification.FLAG_ONGOING_EVENT) != 0 || (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0) return;
            Bundle ex = n.extras;
            String title = str(ex.getCharSequence(Notification.EXTRA_TITLE));
            String text = str(ex.getCharSequence(Notification.EXTRA_BIG_TEXT));
            if (text.isEmpty()) text = str(ex.getCharSequence(Notification.EXTRA_TEXT));
            Parcelable[] msgs = ex.getParcelableArray(Notification.EXTRA_MESSAGES);
            if (msgs != null && msgs.length > 0 && msgs[msgs.length - 1] instanceof Bundle) {
                String last = str(((Bundle) msgs[msgs.length - 1]).getCharSequence("text"));
                if (!last.isEmpty()) text = last;   // newest SMS in a conversation
            }
            if (text.isEmpty() || !DIGIT.matcher(text).find() || !MONEY.matcher(text).find()
                    || !WORD.matcher(text + " " + title).find()) return;
            String key = sbn.getPackageName() + "|" + text.hashCode();
            synchronized (LOCK) {
                if (key.equals(sp.getString("last", ""))) return;   // the same message updated again
                JSONArray q = new JSONArray(sp.getString("queue", "[]"));
                JSONObject o = new JSONObject();
                o.put("title", title.length() > 60 ? title.substring(0, 60) : title);
                o.put("text", text.length() > 600 ? text.substring(0, 600) : text);
                o.put("at", sbn.getPostTime());
                q.put(o);
                while (q.length() > 100) q.remove(0);
                sp.edit().putString("queue", q.toString()).putString("last", key).apply();
            }
            tell(sp);
        } catch (Exception e) {
            // never let a strange notification crash anything
        }
    }

    /** "Payment detected" notice that opens Mizan to review the draft. */
    private void tell(SharedPreferences sp) {
        try {
            if (!NotificationManagerCompat.from(this).areNotificationsEnabled()) return;
            if (Build.VERSION.SDK_INT >= 26) {
                NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
                if (nm.getNotificationChannel("mizan_detect") == null) {
                    nm.createNotificationChannel(new NotificationChannel("mizan_detect", "Detected payments", NotificationManager.IMPORTANCE_DEFAULT));
                }
            }
            Intent i = new Intent(this, MainActivity.class);
            i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            PendingIntent pi = PendingIntent.getActivity(this, 40, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            NotificationCompat.Builder b = new NotificationCompat.Builder(this, "mizan_detect")
                .setSmallIcon(getApplicationInfo().icon)
                .setContentTitle(sp.getString("t", "Mizan"))
                .setContentText(sp.getString("b", "Payment detected. Open Mizan to review it."))
                .setContentIntent(pi)
                .setAutoCancel(true)
                .setOnlyAlertOnce(true);
            NotificationManagerCompat.from(this).notify(7001, b.build());
        } catch (Exception e) {
            // the draft is still waiting in the app
        }
    }
}
""")

write(os.path.join(JAVA, 'MizanDetectPlugin.java'), """package app.mizan.budget;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import androidx.core.app.NotificationManagerCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name = "MizanDetect")
public class MizanDetectPlugin extends Plugin {
    private SharedPreferences sp() {
        return getContext().getSharedPreferences(MizanNotifListener.PREFS, Context.MODE_PRIVATE);
    }

    @PluginMethod
    public void isEnabled(PluginCall call) {
        JSObject r = new JSObject();
        r.put("enabled", NotificationManagerCompat.getEnabledListenerPackages(getContext()).contains(getContext().getPackageName()));
        call.resolve(r);
    }

    @PluginMethod
    public void openSettings(PluginCall call) {
        try {
            Intent i = new Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS");
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("Could not open the settings");
        }
    }

    @PluginMethod
    public void setOn(PluginCall call) {
        boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
        SharedPreferences.Editor e = sp().edit().putBoolean("on", on);
        String t = call.getString("title"), b = call.getString("body");
        if (t != null) e.putString("t", t);
        if (b != null) e.putString("b", b);
        if (!on) e.putString("queue", "[]");
        e.apply();
        call.resolve();
    }

    /** Hands the waiting messages to the app and empties the queue in one step. */
    @PluginMethod
    public void take(PluginCall call) {
        try {
            String q;
            synchronized (MizanNotifListener.LOCK) {
                q = sp().getString("queue", "[]");
                sp().edit().putString("queue", "[]").apply();
            }
            JSObject r = new JSObject();
            r.put("items", new JSArray(q));
            call.resolve(r);
        } catch (Exception e) {
            JSObject r = new JSObject();
            r.put("items", new JSArray());
            call.resolve(r);
        }
    }
}
""")

write(os.path.join(JAVA, 'WidgetCommon.java'), """package app.mizan.budget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import org.json.JSONObject;

final class WidgetCommon {
    private WidgetCommon() {}

    static JSONObject load(Context context) {
        try {
            String raw = context.getSharedPreferences("CapacitorStorage", Context.MODE_PRIVATE).getString("mizan_widget", null);
            if (raw != null) {
                return new JSONObject(raw);
            }
        } catch (Exception e) {
            // fall through to an empty object
        }
        return new JSONObject();
    }

    static PendingIntent open(Context context, int code) {
        Intent i = new Intent(context, MainActivity.class);
        i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(context, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static PendingIntent add(Context context, int code, String query) {
        Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse("mizan://add" + query), context, MainActivity.class);
        i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(context, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    /** A widget that cannot fail: title + one line, tap opens the app. */
    static void fallback(Context context, AppWidgetManager manager, int id) {
        try {
            android.widget.RemoteViews v = new android.widget.RemoteViews(context.getPackageName(), R.layout.mizan_widget_fallback);
            JSONObject o = load(context);
            v.setTextViewText(R.id.w_title, o.optString("title", "Mizan"));
            v.setTextViewText(R.id.w_cap, o.optString("openHint", "Tap to open Mizan"));
            v.setOnClickPendingIntent(R.id.w_root, open(context, 30 + (id % 1000)));
            manager.updateAppWidget(id, v);
        } catch (Exception e) {
            // nothing more we can do
        }
    }

    static void refreshAll(Context context) {
        AppWidgetManager m = AppWidgetManager.getInstance(context);
        int[] small = m.getAppWidgetIds(new ComponentName(context, MizanWidget.class));
        for (int id : small) {
            MizanWidget.update(context, m, id);
        }
        int[] large = m.getAppWidgetIds(new ComponentName(context, MizanWidgetLarge.class));
        for (int id : large) {
            MizanWidgetLarge.update(context, m, id);
        }
    }
}
""")

write(os.path.join(JAVA, 'MizanWidget.java'), """package app.mizan.budget;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.view.View;
import android.widget.RemoteViews;
import org.json.JSONObject;

public class MizanWidget extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) {
            update(context, manager, id);
        }
    }

    static void update(Context context, AppWidgetManager manager, int id) {
        try {
            build(context, manager, id);
        } catch (Exception e) {
            WidgetCommon.fallback(context, manager, id);
        }
    }

    private static void build(Context context, AppWidgetManager manager, int id) {
        RemoteViews v = new RemoteViews(context.getPackageName(), R.layout.mizan_widget);
        JSONObject o = WidgetCommon.load(context);
        boolean pro = o.optBoolean("pro", false);

        v.setTextViewText(R.id.w_title, o.optString("title", "Mizan"));
        v.setTextViewText(R.id.w_date, o.optString("date", ""));
        if (pro) {
            v.setTextViewText(R.id.w_pct, o.optString("pctText", ""));
            v.setTextViewText(R.id.w_cap, o.optString("cap", ""));
            v.setProgressBar(R.id.w_bar, 100, o.optInt("pct", 0), false);
            v.setViewVisibility(R.id.w_bar, View.VISIBLE);
            v.setTextViewText(R.id.w_spend, "\u2212");
            v.setTextViewText(R.id.w_income, "+");
            v.setContentDescription(R.id.w_spend, o.optString("spend", "Spend"));
            v.setContentDescription(R.id.w_income, o.optString("income", "Income"));
            v.setViewVisibility(R.id.w_buttons, View.VISIBLE);
        } else {
            v.setTextViewText(R.id.w_pct, "");
            v.setTextViewText(R.id.w_cap, o.optString("locked", "Open Mizan and go Pro to use the widget"));
            v.setViewVisibility(R.id.w_bar, View.GONE);
            v.setViewVisibility(R.id.w_buttons, View.GONE);
        }

        v.setOnClickPendingIntent(R.id.w_root, WidgetCommon.open(context, 10));
        v.setOnClickPendingIntent(R.id.w_spend, WidgetCommon.add(context, 11, ""));
        v.setOnClickPendingIntent(R.id.w_income, WidgetCommon.add(context, 12, "?type=income"));
        manager.updateAppWidget(id, v);
    }
}
""")

write(os.path.join(JAVA, 'MizanWidgetLarge.java'), """package app.mizan.budget;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.net.Uri;
import android.view.View;
import android.widget.RemoteViews;
import org.json.JSONArray;
import org.json.JSONObject;

public class MizanWidgetLarge extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) {
            update(context, manager, id);
        }
    }

    static void update(Context context, AppWidgetManager manager, int id) {
        try {
            build(context, manager, id);
        } catch (Exception e) {
            WidgetCommon.fallback(context, manager, id);
        }
    }

    private static void build(Context context, AppWidgetManager manager, int id) {
        RemoteViews v = new RemoteViews(context.getPackageName(), R.layout.mizan_widget_large);
        JSONObject o = WidgetCommon.load(context);
        boolean pro = o.optBoolean("pro", false);

        int[] tiles = {R.id.t1, R.id.t2, R.id.t3};
        int[] names = {R.id.t1_name, R.id.t2_name, R.id.t3_name};
        int[] dots = {R.id.t1_dot, R.id.t2_dot, R.id.t3_dot};

        v.setTextViewText(R.id.w_title, o.optString("title", "Mizan"));
        v.setTextViewText(R.id.w_date, o.optString("date", ""));
        v.setOnClickPendingIntent(R.id.w_root, WidgetCommon.open(context, 20));

        if (pro) {
            v.setTextViewText(R.id.w_pct, o.optString("pctText", ""));
            v.setTextViewText(R.id.w_cap, o.optString("cap", ""));
            v.setProgressBar(R.id.w_bar, 100, o.optInt("pct", 0), false);
            v.setViewVisibility(R.id.w_bar, View.VISIBLE);
            v.setViewVisibility(R.id.w_tiles, View.VISIBLE);

            JSONArray cats = o.optJSONArray("cats");
            for (int i = 0; i < 3; i++) {
                if (cats != null && i < cats.length()) {
                    JSONObject c = cats.optJSONObject(i);
                    String catId = c == null ? "" : c.optString("id", "");
                    v.setViewVisibility(tiles[i], View.VISIBLE);
                    v.setTextViewText(names[i], c == null ? "" : c.optString("n", ""));
                    int color = Color.parseColor("#1E6B5A");
                    try {
                        color = Color.parseColor(c == null ? "#1E6B5A" : c.optString("c", "#1E6B5A"));
                    } catch (Exception e) {
                        // keep the default colour
                    }
                    v.setInt(dots[i], "setColorFilter", color);
                    v.setOnClickPendingIntent(tiles[i], WidgetCommon.add(context, 21 + i, "?v=" + Uri.encode(catId)));
                } else {
                    v.setViewVisibility(tiles[i], View.GONE);
                }
            }
            v.setTextViewText(R.id.t4_name, o.optString("other", "Other"));
            v.setOnClickPendingIntent(R.id.t4, WidgetCommon.add(context, 25, ""));
        } else {
            v.setTextViewText(R.id.w_pct, "");
            v.setTextViewText(R.id.w_cap, o.optString("locked", "Open Mizan and go Pro to use the widget"));
            v.setViewVisibility(R.id.w_bar, View.GONE);
            v.setViewVisibility(R.id.w_tiles, View.GONE);
        }
        manager.updateAppWidget(id, v);
    }
}
""")

write(os.path.join(RES, 'values', 'mizan_colors.xml'), """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="mz_surface">#F7FBF8</color>
    <color name="mz_line">#D5DFD9</color>
    <color name="mz_ink">#14221D</color>
    <color name="mz_muted">#566860</color>
    <color name="mz_accent">#1E6B5A</color>
    <color name="mz_tile">#FFFFFF</color>
    <color name="mz_track">#E6ECE8</color>
    <color name="mz_spend_bg">#FCECE9</color>
    <color name="mz_spend_fg">#B3341F</color>
    <color name="mz_income_bg">#1E6B5A</color>
    <color name="mz_income_fg">#FFFFFF</color>
</resources>
""")
write(os.path.join(RES, 'values-night', 'mizan_colors.xml'), """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="mz_surface">#16231E</color>
    <color name="mz_line">#2B3C35</color>
    <color name="mz_ink">#E7EFEA</color>
    <color name="mz_muted">#93A59C</color>
    <color name="mz_accent">#4FB89B</color>
    <color name="mz_tile">#1B2B25</color>
    <color name="mz_track">#2B3C35</color>
    <color name="mz_spend_bg">#3A2A26</color>
    <color name="mz_spend_fg">#F28C77</color>
    <color name="mz_income_bg">#4FB89B</color>
    <color name="mz_income_fg">#0B1512</color>
</resources>
""")

def shape(name, color, radius, stroke=None):
    st = '    <stroke android:width="1dp" android:color="@color/%s" />\n' % stroke if stroke else ''
    write(os.path.join(RES, 'drawable', name + '.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n    <solid android:color="@color/%s" />\n    <corners android:radius="%sdp" />\n%s</shape>\n' % (color, radius, st))
shape('mizan_widget_bg', 'mz_surface', 22, 'mz_line')
shape('mizan_tile_bg', 'mz_tile', 14, 'mz_line')
shape('mizan_btn_spend', 'mz_spend_bg', 14)
shape('mizan_btn_income', 'mz_income_bg', 14)
# white pill tinted per category with setColorFilter (works inside RemoteViews)
write(os.path.join(RES, 'drawable', 'mizan_dot.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n    <solid android:color="#FFFFFF" />\n    <corners android:radius="2dp" />\n</shape>\n')

# Fallback widget: only plain TextViews, shown if building the real widget ever fails,
# so the home screen never shows an empty black box.
write(os.path.join(RES, 'layout', 'mizan_widget_fallback.xml'), """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/w_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/mizan_widget_bg"
    android:gravity="center"
    android:orientation="vertical"
    android:padding="14dp">

    <TextView
        android:id="@+id/w_title"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Mizan"
        android:textColor="@color/mz_accent"
        android:textSize="16sp"
        android:textStyle="bold" />

    <TextView
        android:id="@+id/w_cap"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_marginTop="4dp"
        android:gravity="center"
        android:text="Tap to open Mizan"
        android:textColor="@color/mz_muted"
        android:textSize="12sp" />
</LinearLayout>
""")

BAR = """
        <ProgressBar
            android:id="@+id/w_bar"
            style="?android:attr/progressBarStyleHorizontal"
            android:layout_width="match_parent"
            android:layout_height="5dp"
            android:layout_marginTop="4dp"
            android:max="100"
            android:progress="0"
            android:progressBackgroundTint="@color/mz_track"
            android:progressTint="@color/mz_accent" />
"""

# Small widget: one compact row, 3 x 1 cells. [45% Mizan] [caption + bar] [ - ] [ + ]
write(os.path.join(RES, 'layout', 'mizan_widget.xml'), """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/w_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/mizan_widget_bg"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:paddingStart="12dp"
    android:paddingEnd="8dp"
    android:paddingTop="6dp"
    android:paddingBottom="6dp">

    <LinearLayout
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:orientation="vertical">

        <TextView
            android:id="@+id/w_pct"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:includeFontPadding="false"
            android:textColor="@color/mz_ink"
            android:textSize="20sp"
            android:textStyle="bold" />

        <TextView
            android:id="@+id/w_title"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:maxLines="1"
            android:text="Mizan"
            android:textColor="@color/mz_accent"
            android:textSize="10sp"
            android:textStyle="bold" />
    </LinearLayout>

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_marginStart="10dp"
        android:layout_marginEnd="8dp"
        android:layout_weight="1"
        android:orientation="vertical">

        <TextView
            android:id="@+id/w_cap"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:ellipsize="end"
            android:maxLines="2"
            android:textColor="@color/mz_muted"
            android:textSize="11sp" />
""" + BAR + """
        <TextView
            android:id="@+id/w_date"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:visibility="gone" />
    </LinearLayout>

    <LinearLayout
        android:id="@+id/w_buttons"
        android:layout_width="wrap_content"
        android:layout_height="match_parent"
        android:orientation="horizontal">

        <TextView
            android:id="@+id/w_spend"
            android:layout_width="40dp"
            android:layout_height="match_parent"
            android:layout_marginEnd="6dp"
            android:background="@drawable/mizan_btn_spend"
            android:gravity="center"
            android:minHeight="36dp"
            android:text="−"
            android:textColor="@color/mz_spend_fg"
            android:textSize="20sp"
            android:textStyle="bold" />

        <TextView
            android:id="@+id/w_income"
            android:layout_width="40dp"
            android:layout_height="match_parent"
            android:background="@drawable/mizan_btn_income"
            android:gravity="center"
            android:minHeight="36dp"
            android:text="+"
            android:textColor="@color/mz_income_fg"
            android:textSize="20sp"
            android:textStyle="bold" />
    </LinearLayout>
</LinearLayout>
""")

def tile(i):
    return """        <LinearLayout
            android:id="@+id/t%d"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_marginEnd="5dp"
            android:layout_weight="1"
            android:background="@drawable/mizan_tile_bg"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="4dp">

            <!-- ImageView, not View: home-screen widgets (RemoteViews) refuse a plain View,
                 which made the whole large widget fail to load (empty black box). -->
            <ImageView
                android:id="@+id/t%d_dot"
                android:layout_width="18dp"
                android:layout_height="3dp"
                android:layout_marginBottom="4dp"
                android:scaleType="fitXY"
                android:src="@drawable/mizan_dot"
                android:importantForAccessibility="no" />

            <TextView
                android:id="@+id/t%d_name"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:maxLines="1"
                android:ellipsize="end"
                android:textColor="@color/mz_ink"
                android:textSize="12sp"
                android:textStyle="bold" />
        </LinearLayout>
""" % (i, i, i)

# Large widget: 4 x 2 cells. One header row, the bar, then 3 category tiles + Other.
write(os.path.join(RES, 'layout', 'mizan_widget_large.xml'), """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/w_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/mizan_widget_bg"
    android:orientation="vertical"
    android:padding="10dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">

        <TextView
            android:id="@+id/w_title"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="Mizan"
            android:textColor="@color/mz_accent"
            android:textSize="12sp"
            android:textStyle="bold" />

        <TextView
            android:id="@+id/w_pct"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="8dp"
            android:textColor="@color/mz_ink"
            android:textSize="15sp"
            android:textStyle="bold" />

        <TextView
            android:id="@+id/w_cap"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_marginStart="4dp"
            android:layout_weight="1"
            android:ellipsize="end"
            android:maxLines="1"
            android:textColor="@color/mz_muted"
            android:textSize="11sp" />

        <TextView
            android:id="@+id/w_date"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="6dp"
            android:maxLines="1"
            android:textColor="@color/mz_muted"
            android:textSize="11sp" />
    </LinearLayout>
""" + BAR.replace('android:layout_marginTop="4dp"', 'android:layout_marginTop="5dp"') + """
    <LinearLayout
        android:id="@+id/w_tiles"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_marginTop="8dp"
        android:layout_weight="1"
        android:orientation="horizontal">

""" + tile(1) + tile(2) + tile(3) + """
        <LinearLayout
            android:id="@+id/t4"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:background="@drawable/mizan_tile_bg"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="4dp">

            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:includeFontPadding="false"
                android:text="+"
                android:textColor="@color/mz_accent"
                android:textSize="18sp"
                android:textStyle="bold" />

            <TextView
                android:id="@+id/t4_name"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:maxLines="1"
                android:text="Other"
                android:textColor="@color/mz_ink"
                android:textSize="12sp"
                android:textStyle="bold" />
        </LinearLayout>
    </LinearLayout>
</LinearLayout>
""")

# Sizes: small 3 x 1 cells, large 4 x 2 cells (Android cell size: 70 x n - 30 dp). Both can be stretched.
write(os.path.join(RES, 'xml', 'mizan_widget_info.xml'), """<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="40dp"
    android:minResizeWidth="180dp"
    android:minResizeHeight="40dp"
    android:targetCellWidth="3"
    android:targetCellHeight="1"
    android:updatePeriodMillis="1800000"
    android:initialLayout="@layout/mizan_widget"
    android:previewLayout="@layout/mizan_widget"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
""")
write(os.path.join(RES, 'xml', 'mizan_widget_large_info.xml'), """<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="250dp"
    android:minHeight="110dp"
    android:minResizeWidth="250dp"
    android:minResizeHeight="110dp"
    android:targetCellWidth="4"
    android:targetCellHeight="2"
    android:updatePeriodMillis="1800000"
    android:initialLayout="@layout/mizan_widget_large"
    android:previewLayout="@layout/mizan_widget_large"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
""")

# ---- manifest: widget receiver, mizan://add link, notification permission
mf = os.path.join(APP, 'AndroidManifest.xml')
m = open(mf, encoding='utf-8').read()
if '.MizanWidget"' not in m:
    receiver = '''
        <receiver android:name=".MizanWidget" android:exported="true">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/mizan_widget_info" />
        </receiver>
        <receiver android:name=".MizanWidgetLarge" android:exported="true">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/mizan_widget_large_info" />
        </receiver>
'''
    assert '</application>' in m
    m = m.replace('</application>', receiver + '    </application>', 1)
    link = '''            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="mizan" android:host="add" />
            </intent-filter>
'''
    mm = re.search(r'<activity\b[^>]*MainActivity[^>]*>.*?</activity>', m, re.S)
    assert mm, 'MainActivity block not found'
    block = mm.group(0)
    m = m.replace(block, block.replace('</activity>', link + '        </activity>'), 1)
if '.MizanNotifListener"' not in m:
    svc = '''
        <service android:name=".MizanNotifListener"
            android:label="Mizan: detect payments"
            android:permission="android.permission.BIND_NOTIFICATION_LISTENER_SERVICE"
            android:exported="true">
            <intent-filter>
                <action android:name="android.service.notification.NotificationListenerService" />
            </intent-filter>
        </service>
'''
    m = m.replace('</application>', svc + '    </application>', 1)
if 'POST_NOTIFICATIONS' not in m:
    m = m.replace('</manifest>', '    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n</manifest>', 1)
open(mf, 'w', encoding='utf-8').write(m)

# ---- androidx.biometric for the fingerprint unlock
gradle = os.path.join('android', 'app', 'build.gradle')
g = open(gradle, encoding='utf-8').read()
if 'androidx.biometric:biometric' not in g:
    mm = re.search(r'\ndependencies\s*\{', g)
    assert mm, 'dependencies block not found in app/build.gradle'
    g = g[:mm.end()] + '\n    implementation "androidx.biometric:biometric:1.1.0"' + g[mm.end():]
    open(gradle, 'w', encoding='utf-8').write(g)
print('Mizan widget, fingerprint unlock and link added')
