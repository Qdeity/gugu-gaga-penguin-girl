# 飞科，飞飞鼠（Faker动画形象）

## 图片展示

以下为提供的角色三视图参考图和 Blender 建模视图。

![角色三视图参考](renders/codex-clipboard-b1aaa1c1-9380-4724-8af3-dba7fb1cbfce.jpg)

![Blender 正面视图](renders/codex-clipboard-add2c5cd-730e-41e4-a998-6be334d6f7a4.png)

![Blender 侧面视图](renders/codex-clipboard-0fbfb9b4-5560-4f97-a4ab-f265a5aa47e2.png)

## 仓库内企鹅女孩模型的渲染

![企鹅女孩模型三视图](renders/final_turnaround.png)

---

# 企鹅兜帽女孩 · Blender 三视图重建

这是依据 `reference_threeview.png` 单张参考图（左→右为正面 / 左侧面 / 背面）做的可编辑几何重建。目标是轮廓、比例、角色特征与三视图对应关系尽量接近参考；**它不是摄影测量结果，也不是宣称与参考逐像素一致的精确复制件**。详见下文「还原范围与已知偏差」。

## 主要交付物

| 文件 | 内容 |
|---|---|
| [`penguin_girl.blend`](penguin_girl.blend) | 主场景，Blender 5.2.3 LTS 保存，可直接打开、编辑和渲染；默认相机 `CAM_Front`。 |
| [`renders/final_turnaround.png`](renders/final_turnaround.png) | 2400 × 1362，带标签的正 / 左侧 / 背三视图总览（主图）。 |
| [`renders/comparison_reference_vs_model.png`](renders/comparison_reference_vs_model.png) | 2010 × 2420，参考三视图与模型三视图同序上下对照。 |
| [`renders/final_front.png`](renders/final_front.png) · [`final_side.png`](renders/final_side.png) · [`final_back.png`](renders/final_back.png) | 单张最终渲染，760 × 1180，白底，Cycles 48 samples + 降噪。 |
| [`renders/final_beauty.png`](renders/final_beauty.png) | 900 × 1207，三分之四透视补图，仅作补充展示。 |
| [`build_model.py`](build_model.py) | 从空场景开始、程序化建立全模型与摄影棚的脚本；运行后写出 `.blend`。 |
| [`render_views.py`](render_views.py) | 读取 `.blend` 并用四台命名相机输出图片（命令行参数见下）。 |
| [`make_deliverables.py`](make_deliverables.py) | 用 Pillow 把四张渲染排版成三视图总览与参考对照图。 |

参考文件为 [`reference_threeview.png`](reference_threeview.png)（2010 × 1206）；`reference_original.png` 是手机原始图。`renders/preview_*.png`（500 × 780）是迭代时的小样，可忽略，最终以 `final_*` 为准。

## 场景里有什么

角色是真正的三维网格，**没有把参考图当平面贴片或背景板**：场景中没有图像纹理节点，`bpy.data.images` 也为空；材质只是程序化纯色 / 简单节点占位。

- 角色集合：`01_Hood_Penguin`（9）、`02_Face_Head`（39）、`03_Hair`（33）、`04_Onesie_Body`（9）、`05_Collar_Pendant`（17），共 **107 个角色 mesh、115,177 个顶点、118,565 个面**（保存前的基础网格计数，61 个修改器仍为未应用状态，方便继续编辑）。
- 根空物体：`PenguinGirl_ROOT`。所有角色部件均为独立命名、独立材质槽的对象，可单独选择/改形。
- 摄影棚集合 `STUDIO_RenderRig`：4 台相机、4 盏 AREA 面光、`Studio_Floor` 地面，以及一张透明的柔化接触阴影片 `Studio_Contact_Shadow`。后者与地面一样是灯光/渲染用的摄影棚道具，不属于角色；即使隐藏它，Cycles 仍会渲染画面内的真实接触阴影，只是更淡。摄影棚合起来共 2 个 mesh，所以打开文件会看到 109 个 mesh 对象。
- 25 个材质：深蓝紫兜帽/连体服、奶油色肚皮和内翼下侧、暖粉皮肤、炭黑发、金黄企鹅嘴/脚、银项圈、金属灰鱼骨吊坠等；有少量程序化微表面 bump，**没有织物/头发贴图**。

主要几何部件：

- 兜帽：贴合头部轮廓的兜帽壳、金黄企鹅嘴、两只白圈黑瞳企鹅眼、左侧（模型 +X 侧）的三趾白色脚印徽记。
- 脸：脸颊/头部皮肤、大眼（巩膜、分层虹膜、瞳孔、高光）、睫毛、眉、鼻、张开的嘴、上牙、舌、腮红斜线。
- 头发：连续梳齿状刘海帘 + 5 条细发丝、发帽、两侧波波头锁发、鬓发、太阳穴桥接发与发梢。
- 身体：梨形连体服躯干、白肚皮、左右鳍袖及奶油色下侧、两只三趾脚、粗尾。
- 配饰：带厚度的银项圈、吊环与吊杆、鱼骨（鱼头、眼、脊柱、5 对鱼骨刺和尾鳍）。吊坠沿胸前表面贴合，未穿插进肚皮。

## 相机、灯光与渲染

- 渲染器 Cycles（CPU），Standard 色彩管理，`exposure 0`，降噪开启。保存的 `.blend`：760 × 1180，默认相机 `CAM_Front`。
- 三视图为**近正交**相机，`orthographic scale 11.25`：`CAM_Front` (0,−32,7.2)→(0,0,5.02)、`CAM_Side_LeftProfile` (+32,0.56,7.2)→(0,0.56,5.02)、`CAM_Back` (0,32,7.2)→(0,0,5.02)。刻意保留约 3.9° 的轻微俯视，否则在这个白底棚里几乎读不到脚背和落地接触阴影。参考本身也略偏俯视。
- 另有透视相机 `CAM_Beauty_ThreeQuarter`，位置 (11.5,−24,8.2)，朝向 (0,0.25,5.1)，lens 76。
- 灯光：KEY 760 W、FILL 280 W、RIM 420 W、TOP 230 W 四面光；世界环境强度 0.95；`Studio_Floor` 用相机射线补光把背景提到近白，并保留脚下阴影。

复现（PowerShell；按本机路径可自行修改 Blender / Python 路径）：

```powershell
$dir = 'C:\Users\11577\Documents\deepseek-harness\default-workspace\penguin_girl'
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --python "$dir\build_model.py"
& $blender -b "$dir\penguin_girl.blend" --python "$dir\render_views.py" -- `
    --views front,side,back --resx 760 --resy 1180 --samples 48 --prefix final
& $blender -b "$dir\penguin_girl.blend" --python "$dir\render_views.py" -- `
    --views beauty --resx 900 --resy 1050 --samples 48 --prefix final
& 'C:\Users\11577\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe' `
    "$dir\make_deliverables.py"
```

`build_model.py` 会从 `bpy.ops.wm.read_factory_settings(use_empty=True)` 开始重建并覆盖 `penguin_girl.blend`；如果只想看模型或微调，直接编辑 `.blend` 即可，无需重新跑脚本。

## 还原范围与已知偏差（请先看）

这份文件是一次**单张参考的视觉拟合**，取舍原则是让正/侧/背三个视图中「至少同时成立」：大轮廓、部件位置、标志性特征和主要颜色关系优先；参考里互相矛盾的细节、绒毛级细节和精确面部刻画没有做到一一复刻。

1. **参考自身三个视角并不完全一致**。正、侧视的头发（尤其太阳穴飞翘与两侧波波头）明显超出兜帽轮廓，但背视兜帽后方却是光滑、几乎没有外露头发；正面是张嘴笑，侧视嘴部却是收敛的侧向微笑。为了让同一个三维模型在三个方向的投影都尽量合理，本模型选择：把两侧头发收进兜帽轮廓以内（保留短飞翘/发束，但幅度比参考小），背面保留干净兜帽，嘴沿用同一套正面张嘴几何。这是最明显的差异，不是意外露馅。
2. **尾巴做了折中**。参考侧视的尾巴更贴地、更长；但那样会在正视图露出尾尖，而参考正视看不到尾巴。本模型把尾尖抬高、略缩短（尾尖约 z=0.60），以保正、背轮廓；侧视尾巴因此比参考略短、略水平。
3. **头发是简化的参数化发束**。刘海是连续的梳齿帘网格，侧后发由若干椭圆截面发束+发帽组成；没有参考里的细密干涉发丝和柔顺流体感，侧视尤其显得分束较粗、条理偏碎。刘海边缘、太阳穴接缝仍能看出几何拼接感。
4. **材质只是占位**。没有还原参考的毛绒绒布表面、边缘绒毛、织物纹理与真实毛发光泽；用纯色 Principled 材质和很轻的噪声 bump 代替。银项圈/鱼骨是光滑金属近似，不是真实反射扫描。眼睛是分层网格叠虹膜，比参考的大眼更「硬」、更圆、白圈略厚；肤色也偏均匀。
5. **其他简化**：脚趾瓣、鳍袖下侧、兜帽脚印徽记、鱼骨等均按参考测形后手工近似；没有逐一复刻参考的法线接缝、缝线、布料堆叠、轻微不对称和指/趾级软形变。参考里脸部/发型的更细微表情变化也未全部追到。
6. **没有多视角标定数据，也没有深度数据**。建模时以三视图的像素量比例（约 97 px = 1 场景单位）反复目测对齐，场景单位为 0.1 m、角色高约 1.013 m，这只是设定，不代表真实尺寸。这里没有「数学上完全一致」或「逐像素匹配」的声明；若要继续提高，可优先细化侧发/刘海、面部眼睛比例与全身毛绒表面。

## 验收状态

- 重新以 headless 方式打开 `penguin_girl.blend` 成功：118 个对象（107 角色 mesh + 2 摄影棚 mesh + 4 相机 + 4 灯 + 1 根空物体），无图像纹理，`scene.camera == CAM_Front`，默认渲染设置为 Cycles / 760×1180。
- 四张最终图都是从这份保存的 `.blend` 经 `render_views.py` 输出；三视图为同一模型、同一灯光、同一地板与阴影。对照图只是将参考与渲染排版，没有对模型画面做修图或变形。
- 重新执行 `build_model.py` 可重建场景；`build_log.txt`、`render_final_log.txt`、`render_beauty_log.txt` 留有最近一次构建/渲染输出。
