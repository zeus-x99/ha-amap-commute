# 高德通勤

Home Assistant 自定义集成，使用高德 Web 服务 API 查询驾车通勤时间、距离和路况。可以按顺序设置多个地点，查看备选方案、拥堵里程和逐段导航，并按目标到达时间估算最晚出发时间。

## 安装集成

1. 将本仓库的 `custom_components/amap_commute` 目录复制到 Home Assistant 配置目录的 `custom_components/` 下。
2. 重启 Home Assistant，进入 **设置 → 设备与服务 → 添加集成**，搜索 **高德通勤**。
3. 填写路线名称及自己的高德 **Web 服务** Key。可搜索地名并选择候选地点，也可输入 GCJ-02 坐标。按出发顺序添加地点后保存。

每条路线有通勤时间、通勤距离、路线方案、自动更新开关，以及更新开始和结束时间两个 `time` 实体。可以用 `time.set_value` 在自动化中调整时段。时段按 Home Assistant 当地时间生效，起止时间相同表示全天，结束早于开始表示跨午夜。默认刷新间隔为 15 分钟。

## 安装通勤卡

1. 将 `www/amap-commute-card.js` 复制到 Home Assistant 配置目录的 `www/` 下。
2. 在仪表盘资源中添加 `/local/amap-commute-card.js`，类型选择 **JavaScript 模块**。
3. 编辑仪表盘，添加手动卡片，填入以下配置。

```yaml
type: custom:amap-commute-card
```

卡片自动列出已配置的路线，支持切换方案、查看路线详情及最近更新时间。页面会根据所选方案的车程每分钟计算预计提前或晚到多久，计算在浏览器本地完成。
