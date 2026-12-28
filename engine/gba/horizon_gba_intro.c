#include "global.h"
#include "gpu_regs.h"
#include "horizon_gba_intro.h"
#include "main.h"
#include "m4a.h"
#include "palette.h"
#include "pokemon.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "task.h"
#include "title_screen.h"
#include "trainer_pokemon_sprites.h"
#include "trig.h"
#include "constants/rgb.h"
#include "constants/songs.h"

enum
{
    FLIGHT_START = 192,
    REGION_TIME = 84,
    STADIUM_START = FLIGHT_START + 4 * REGION_TIME,
    FLASH_START = 870,
    INTRO_END = 930,
};

#define tFrame data[0]
#define tMon data[1]
#define tSpark(i) data[2 + (i)]
#define SPARK_COUNT 6

static const u32 sOcean[] = INCBIN_U32("graphics/horizon_intro/ocean.4bpp");
static const u32 sOceanMaps[] = INCBIN_U32("graphics/horizon_intro/ocean.bin");
static const u16 sOceanPal[] = INCBIN_U16("graphics/horizon_intro/ocean.gbapal");
static const u32 sFlight[] = INCBIN_U32("graphics/horizon_intro/flight.4bpp");
static const u32 sFlightMaps[] = INCBIN_U32("graphics/horizon_intro/flight.bin");
static const u16 sRegions[] = INCBIN_U16("graphics/horizon_intro/flight.gbapal");
static const u32 sStadium[] = INCBIN_U32("graphics/horizon_intro/stadium.4bpp");
static const u32 sArena[] = INCBIN_U32("graphics/horizon_intro/arena.4bpp");
static const u32 sStadiumMaps[] = INCBIN_U32("graphics/horizon_intro/stadium.bin");
static const u16 sStadiumPal[] = INCBIN_U16("graphics/horizon_intro/stadium.gbapal");
static const u32 sSpark[] = INCBIN_U32("graphics/horizon_intro/spark.4bpp");

static const union AnimCmd sSparkAnims[][2] =
{
    {ANIMCMD_FRAME(0, 0), ANIMCMD_END},
    {ANIMCMD_FRAME(1, 0), ANIMCMD_END},
    {ANIMCMD_FRAME(2, 0), ANIMCMD_END},
};

static const struct SpriteTemplate sSparkTemplate =
{
    .tileTag = TAG_NONE,
    .paletteTag = TAG_NONE,
    .oam = &(const struct OamData){.size = SPRITE_SIZE(16x16), .shape = SPRITE_SHAPE(16x16)},
    .images = (const struct SpriteFrameImage[]){
        {sSpark, 128}, {sSpark + 32, 128}, {sSpark + 64, 128},
    },
    .anims = (const union AnimCmd *const[]){sSparkAnims[0], sSparkAnims[1], sSparkAnims[2]},
    .callback = SpriteCallbackDummy,
};

static void VBlankCB_HorizonIntro(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void ClearIntroRegs(void)
{
    u32 offset;

    SetGpuReg(REG_OFFSET_DISPCNT, 0);
    for (offset = REG_OFFSET_BG0CNT; offset <= REG_OFFSET_BG3VOFS; offset += 2)
        SetGpuReg(offset, 0);
    for (offset = REG_OFFSET_WIN0H; offset <= REG_OFFSET_WINOUT; offset += 2)
        SetGpuReg(offset, 0);
    SetGpuReg(REG_OFFSET_BLDCNT, 0);
    SetGpuReg(REG_OFFSET_BLDALPHA, 0);
    SetGpuReg(REG_OFFSET_BLDY, 0);
}

static void ReleaseMon(struct Task *task)
{
    if (task->tMon >= 0)
    {
        FreeAndDestroyMonPicSprite(task->tMon);
        task->tMon = -1;
    }
}

static void EndIntro(u8 taskId)
{
    ReleaseMon(&gTasks[taskId]);
    DestroyTask(taskId);
    ClearIntroRegs();
    ResetSpriteData();
    FreeAllSpritePalettes();
    ResetPaletteFade();
    FillPalette(RGB_BLACK, 0, PLTT_SIZE);
    // Keep the VBlank transfer for one final empty OAM and palette upload.
    m4aSongNumStop(MUS_INTRO);
    SetMainCallback2(CB2_InitTitleScreen);
}

static void Twinkle(u32 frame)
{
    static const u16 stars[] = {RGB(12, 15, 23), RGB(20, 27, 31), RGB_WHITE, RGB(20, 27, 31)};
    static const u16 waves[] = {RGB(9, 12, 21), RGB(14, 19, 27), RGB(12, 15, 24), RGB(8, 10, 19)};
    u32 i;

    for (i = 0; i < 3; i++)
    {
        LoadPalette(&stars[((frame >> 3) + i) & 3], 13 + i, sizeof(u16));
        LoadPalette(&waves[((frame >> 2) + i) & 3], BG_PLTT_ID(2) + 13 + i, sizeof(u16));
    }
}

static void Ocean(struct Task *task, s32 frame)
{
    static const u16 gold[][4] =
    {
        {0, RGB(31, 16, 3), RGB(31, 27, 10), RGB_WHITE},
        {0, RGB(18, 11, 12), RGB(31, 18, 4), RGB(31, 29, 15)},
        {0, RGB(10, 9, 15), RGB(19, 13, 12), RGB(30, 18, 5)},
    };
    s32 i;

    if (frame == 0)
    {
        DmaCopy32(3, sOcean, (void *)VRAM, sizeof(sOcean));
        DmaCopy32(3, sOceanMaps, (void *)BG_SCREEN_ADDR(28), sizeof(sOceanMaps));
        LoadPalette(sOceanPal, 0, sizeof(sOceanPal));
        for (i = 0; i < ARRAY_COUNT(gold); i++)
            LoadPalette(gold[i], OBJ_PLTT_ID(i), sizeof(gold[i]));
        for (i = 0; i < SPARK_COUNT; i++)
        {
            task->tSpark(i) = CreateSprite(&sSparkTemplate, 0, 0, i);
            gSprites[task->tSpark(i)].oam.paletteNum = i / 2;
            StartSpriteAnim(&gSprites[task->tSpark(i)], i / 2);
        }
        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_BG3_ON | DISPCNT_BG2_ON | DISPCNT_OBJ_ON | DISPCNT_OBJ_1D_MAP);
    }
    Twinkle(frame);
    SetGpuReg(REG_OFFSET_BG2HOFS, frame / 3);
    for (i = 0; i < SPARK_COUNT; i++)
    {
        s32 t = frame - 14 - 4 * i;
        struct Sprite *sprite = &gSprites[task->tSpark(i)];
        sprite->invisible = t < 0 || t > 128;
        if (!sprite->invisible)
        {
            sprite->x = 248 - t;
            sprite->y = 34 + (t >> 1) - Sin(t, 30);
        }
    }
    if (frame <= 24)
        BlendPalettes(PALETTES_ALL, 16 - frame * 16 / 24, RGB_BLACK);
    if (frame > 110)
        BlendPalettes(1 << 1, min(7, (frame - 110) / 5), RGB(31, 20, 6));
    if (frame >= FLIGHT_START - 17)
    {
        u32 coeff = frame - (FLIGHT_START - 17);
        BlendPalettes(PALETTES_ALL & ~(1 << 1), coeff, RGB_WHITE);
        BlendPalettesFine(1 << 1, gPlttBufferFaded, gPlttBufferFaded, coeff, RGB_WHITE);
    }
}

static void Flight(struct Task *task, s32 frame)
{
    static const enum Species species[] =
    {
        SPECIES_HO_OH, SPECIES_CHARIZARD, SPECIES_RAYQUAZA, SPECIES_GIRATINA_ORIGIN,
    };
    s32 region = frame / REGION_TIME;
    s32 t = frame % REGION_TIME;
    s32 x = 120 - (t - 42) * 2 - (t - 42) * (t - 42) * (t - 42) / 1024;
    s32 y = 66 + Sin((t * 3 + region * 64) & 255, 11);

    if (frame == 0)
    {
        ResetSpriteData();
        DmaCopy32(3, sFlight, (void *)VRAM, sizeof(sFlight));
        DmaCopy32(3, sFlightMaps, (void *)BG_SCREEN_ADDR(28), sizeof(sFlightMaps));
        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_BG_ALL_ON | DISPCNT_OBJ_ON | DISPCNT_OBJ_1D_MAP);
    }
    if (t == 0)
    {
        // Decompression may cross VBlank. Keep the outgoing white palette until ready.
        gPaletteFade.bufferTransferDisabled = TRUE;
        ReleaseMon(task);
        LoadPalette(&sRegions[16 * region], 0, PLTT_SIZE_4BPP);
        task->tMon = CreateMonPicSprite(species[region], FALSE, 0, TRUE, x, y, 0, TAG_NONE);
    }
    if (task->tMon >= 0)
    {
        struct Sprite *mon = &gSprites[task->tMon];
        mon->x = x;
        mon->y = y;
        mon->oam.priority = 1;
    }
    SetGpuReg(REG_OFFSET_BG2HOFS, -frame);
    SetGpuReg(REG_OFFSET_BG1HOFS, -frame * 2);
    SetGpuReg(REG_OFFSET_BG0HOFS, -frame * 4);
    if (t <= 8)
        BlendPalettes(PALETTES_ALL, (8 - t) * 2, RGB_WHITE);
    gPaletteFade.bufferTransferDisabled = FALSE;
    if (t >= REGION_TIME - 9)
        BlendPalettes(PALETTES_ALL, (t - (REGION_TIME - 9)) * 2, RGB_WHITE);
}

static void Stadium(struct Task *task, s32 frame)
{
    // 96 * smoothstep(pan / 270), rounded to the nearest scanline.
    s32 pan = min(frame, 270);
    s32 y = (pan * pan * (810 - 2 * pan) * 96 + 9841500) / 19683000;
    s32 sweep = Sin((frame * 2) & 255, 15);

    if (frame == 0)
    {
        gPaletteFade.bufferTransferDisabled = TRUE;
        ReleaseMon(task);
        DmaCopy32(3, sStadium, (void *)VRAM, sizeof(sStadium));
        DmaCopy32(3, sArena, (void *)BG_CHAR_ADDR(2), sizeof(sArena));
        DmaCopy32(3, sStadiumMaps, (void *)BG_SCREEN_ADDR(28), sizeof(sStadiumMaps));
        LoadPalette(sStadiumPal, 0, sizeof(sStadiumPal));
        SetGpuReg(REG_OFFSET_BG0CNT, BGCNT_CHARBASE(2) | BGCNT_SCREENBASE(31));
        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_BG_ALL_ON);
        SetGpuReg(REG_OFFSET_BLDCNT, BLDCNT_TGT1_BG1 | BLDCNT_TGT1_BG2 | BLDCNT_EFFECT_BLEND
                  | BLDCNT_TGT2_BG2 | BLDCNT_TGT2_BG3);
        SetGpuReg(REG_OFFSET_BLDALPHA, BLDALPHA_BLEND(5, 15));
        SetGpuReg(REG_OFFSET_BG0HOFS, 0);
    }
    SetGpuReg(REG_OFFSET_BG2HOFS, sweep);
    SetGpuReg(REG_OFFSET_BG1HOFS, 16 - sweep);
    SetGpuReg(REG_OFFSET_BG0VOFS, y);
    SetGpuReg(REG_OFFSET_BG1VOFS, y);
    SetGpuReg(REG_OFFSET_BG2VOFS, y);
    SetGpuReg(REG_OFFSET_BG3VOFS, y);
    Twinkle(frame);
    if (frame <= 32)
        BlendPalettes(PALETTES_ALL, 16 - frame / 2, RGB_WHITE);
    gPaletteFade.bufferTransferDisabled = FALSE;
    if (frame == FLASH_START - STADIUM_START)
        FadeOutBGM(2);
    if (frame >= FLASH_START - STADIUM_START)
    {
        s32 flash = frame - (FLASH_START - STADIUM_START);
        if (flash < 32)
            BlendPalettes(PALETTES_ALL, flash / 2, RGB(31, 29, 21));
        else
        {
            SetGpuReg(REG_OFFSET_BLDCNT, 0);
            FillPalette(flash < 44 ? RGB_WHITE : RGB_WHITE - (flash - 44) * RGB(2, 2, 2), 0, PLTT_SIZE);
        }
    }
}

static void Task_HorizonIntro(u8 taskId)
{
    struct Task *task = &gTasks[taskId];
    s32 frame = task->tFrame++;

    if (JOY_HELD(A_BUTTON | START_BUTTON | B_BUTTON | SELECT_BUTTON) || frame >= INTRO_END)
        EndIntro(taskId);
    else if (frame < FLIGHT_START)
        Ocean(task, frame);
    else if (frame < STADIUM_START)
        Flight(task, frame - FLIGHT_START);
    else
        Stadium(task, frame - STADIUM_START);
}

void CB2_HorizonIntro(void)
{
    if (gMain.state == 0)
    {
        u32 i;
        u8 taskId;

        SetVBlankCallback(NULL);
        ScanlineEffect_Stop();
        ClearIntroRegs();
        ResetPaletteFade();
        ResetTasks();
        ResetSpriteData();
        FreeAllSpritePalettes();
        for (i = 0; i < 4; i++)
            SetGpuReg(REG_OFFSET_BG0CNT + i * 2, BGCNT_PRIORITY(i) | BGCNT_SCREENBASE(31 - i));
        taskId = CreateTask(Task_HorizonIntro, 0);
        gTasks[taskId].tMon = -1;
        SetVBlankCallback(VBlankCB_HorizonIntro);
        m4aSongNumStart(MUS_INTRO);
        gMain.state++;
    }
    RunTasks();
    AnimateSprites();
    BuildOamBuffer();
}
