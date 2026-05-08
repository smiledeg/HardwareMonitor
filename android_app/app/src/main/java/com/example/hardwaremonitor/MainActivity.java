package com.example.hardwaremonitor;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.SocketException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.URL;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;

public class MainActivity extends Activity {
    private LinearLayout mainLayout;
    private TextView tvStatus;
    private static final int UDP_PORT = 9000;
    private static final String MESSAGE_PREFIX = "HARDWARE_MONITOR:";
    private volatile boolean running = true;
    private String serverUrl = null;
    private ExecutorService executor;
    private Handler uiHandler;
    private TextView cpuTemp, cpuLoad, cpuFreq;
    private TextView gpuName, gpuTemp, gpuPower, gpuLoad;
    private TextView memInfo;
    private LinearLayout netContainer;
    private TextView tvUpdateTime;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        
        uiHandler = new Handler(Looper.getMainLooper());
        executor = Executors.newFixedThreadPool(2);
        
        initViews();
        startUdpListener();
    }

    private void initViews() {
        mainLayout = findViewById(R.id.main_layout);
        tvStatus = findViewById(R.id.tv_status);
        cpuTemp = findViewById(R.id.cpu_temp);
        cpuLoad = findViewById(R.id.cpu_load);
        cpuFreq = findViewById(R.id.cpu_freq);
        gpuName = findViewById(R.id.gpu_name);
        gpuTemp = findViewById(R.id.gpu_temp);
        gpuPower = findViewById(R.id.gpu_power);
        gpuLoad = findViewById(R.id.gpu_load);
        memInfo = findViewById(R.id.mem_info);
        netContainer = findViewById(R.id.net_container);
        tvUpdateTime = findViewById(R.id.tv_update_time);
    }

    private void startUdpListener() {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                DatagramSocket socket = null;
                try {
                    socket = new DatagramSocket(UDP_PORT);
                    socket.setBroadcast(true);
                    byte[] buf = new byte[256];
                    
                    while (running) {
                        DatagramPacket packet = new DatagramPacket(buf, buf.length);
                        socket.receive(packet);
                        
                        String message = new String(packet.getData(), 0, packet.getLength());
                        if (message.startsWith(MESSAGE_PREFIX)) {
                            String portStr = message.substring(MESSAGE_PREFIX.length());
                            int port = Integer.parseInt(portStr.trim());
                            String serverIp = packet.getAddress().getHostAddress();
                            serverUrl = "http://" + serverIp + ":" + port + "/data";
                            
                            runOnUiThread(new Runnable() {
                                @Override
                                public void run() {
                                    tvStatus.setText("已连接到: " + serverIp);
                                    Toast.makeText(MainActivity.this, "已连接到服务器: " + serverIp, Toast.LENGTH_SHORT).show();
                                }
                            });
                            
                            startDataFetching();
                        }
                    }
                } catch (Exception e) {
                    e.printStackTrace();
                    runOnUiThread(new Runnable() {
                        @Override
                        public void run() {
                            tvStatus.setText("UDP监听错误: " + e.getMessage());
                        }
                    });
                } finally {
                    if (socket != null && !socket.isClosed()) {
                        socket.close();
                    }
                }
            }
        });
    }

    private void startDataFetching() {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                while (running && serverUrl != null) {
                    fetchData();
                    try {
                        Thread.sleep(2000);
                    } catch (InterruptedException e) {
                        break;
                    }
                }
            }
        });
    }

    private void fetchData() {
        try {
            URL url = new URL(serverUrl);
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3000);
            
            BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()));
            StringBuilder response = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) {
                response.append(line);
            }
            reader.close();
            
            JSONObject data = new JSONObject(response.toString());
            updateUI(data);
            
        } catch (Exception e) {
            e.printStackTrace();
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    tvStatus.setText("数据获取错误: " + e.getMessage());
                }
            });
        }
    }

    private void updateUI(JSONObject data) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                try {
                    // CPU
                    if (data.has("cpu")) {
                        JSONObject cpu = data.getJSONObject("cpu");
                        findViewById(R.id.cpu_section).setVisibility(android.view.View.VISIBLE);
                        if (cpu.has("temp")) {
                            cpuTemp.setText("温度: " + cpu.getDouble("temp") + "°C");
                        }
                        if (cpu.has("load")) {
                            cpuLoad.setText("负载: " + cpu.getDouble("load") + "%");
                        }
                        if (cpu.has("freq")) {
                            cpuFreq.setText("频率: " + cpu.getDouble("freq") + " MHz");
                        }
                    }
                    
                    // GPU
                    if (data.has("gpu")) {
                        JSONArray gpuArray = data.getJSONArray("gpu");
                        if (gpuArray.length() > 0) {
                            JSONObject gpu = gpuArray.getJSONObject(0);
                            findViewById(R.id.gpu_section).setVisibility(android.view.View.VISIBLE);
                            if (gpu.has("name")) {
                                gpuName.setText("GPU: " + gpu.getString("name"));
                            }
                            if (gpu.has("temp")) {
                                gpuTemp.setText("温度: " + gpu.getDouble("temp") + "°C");
                            }
                            if (gpu.has("power")) {
                                gpuPower.setText("功耗: " + gpu.getDouble("power") + " W");
                            }
                            if (gpu.has("load")) {
                                gpuLoad.setText("负载: " + gpu.getDouble("load") + "%");
                            }
                        }
                    }
                    
                    // Memory
                    if (data.has("memory")) {
                        JSONObject mem = data.getJSONObject("memory");
                        findViewById(R.id.mem_section).setVisibility(android.view.View.VISIBLE);
                        double used = mem.getDouble("used");
                        double total = mem.getDouble("total");
                        double percent = mem.getDouble("percent");
                        memInfo.setText(String.format("内存: %.1f / %.1f GB (%.1f%%)", used, total, percent));
                    }
                    
                    // Network
                    if (data.has("network")) {
                        JSONArray netArray = data.getJSONArray("network");
                        findViewById(R.id.net_section).setVisibility(android.view.View.VISIBLE);
                        netContainer.removeAllViews();
                        
                        for (int i = 0; i < netArray.length(); i++) {
                            JSONObject nic = netArray.getJSONObject(i);
                            TextView nicView = new TextView(MainActivity.this);
                            nicView.setTextColor(0xFFFFFFFF);
                            nicView.setTextSize(14);
                            nicView.setPadding(0, 8, 0, 8);
                            
                            String nicInfo = nic.getString("name") + "\n";
                            if (nic.has("upload")) {
                                double upload = nic.getDouble("upload");
                                String upStr = upload < 1024 ? String.format("↑ %.1f KB/s", upload) : String.format("↑ %.1f MB/s", upload/1024);
                                nicInfo += upStr + "  ";
                            }
                            if (nic.has("download")) {
                                double download = nic.getDouble("download");
                                String downStr = download < 1024 ? String.format("↓ %.1f KB/s", download) : String.format("↓ %.1f MB/s", download/1024);
                                nicInfo += downStr;
                            }
                            nicView.setText(nicInfo);
                            netContainer.addView(nicView);
                        }
                    }
                    
                    // Update time
                    if (data.has("time")) {
                        tvUpdateTime.setText("更新时间: " + data.getString("time"));
                    }
                    
                } catch (Exception e) {
                    e.printStackTrace();
                }
            }
        });
    }

    @Override
    protected void onDestroy() {
        running = false;
        if (executor != null) {
            executor.shutdownNow();
        }
        super.onDestroy();
    }
}
