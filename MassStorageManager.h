#pragma once

#include <pico/stdlib.h>
#include "ROMImageManager.h"

#ifdef MASS_STORAGE_DEBUG
// More time needed when in debug mode, as it takes time to upload debug information to the console!
#define MASS_STORAGE_REFRESH_EJECTION_DURATION_MS 5000
#else
#define MASS_STORAGE_REFRESH_EJECTION_DURATION_MS 1000
#endif
#define MASS_STORAGE_REFRESH_INJECTION_DURATION_MS 4000
#define MASS_STORAGE_FIRST_INJECTION_DURATION_MS 100

#define DISK_BLOCK_COUNT ((DISK_BLOCK_COUNT_ROM) + (DISK_BLOCK_COUNT_RAM))
#define DISK_BLOCK_COUNT_ROM 256 // 128kB ROM image
#define DISK_BLOCK_COUNT_RAM 120 // Clusters kept in RAM: root directory, embedded files, folders and files created by the host OS
#define DISK_BLOCK_SIZE 512

// Disk layout (in sectors):
//   0                      boot sector
//   1 .. FAT_BLOCK_COUNT   FAT (FAT12, a single copy)
//   FAT_BLOCK_COUNT + 1    root directory (handled internally as cluster index 1)
//   FAT_BLOCK_COUNT + 2 .. data clusters (FAT cluster numbers 2..)
// Internal cluster index = lba - FAT_BLOCK_COUNT (VFAT[0] and VFAT[1] are the 2 reserved FAT entries)
// FAT12 entries are 12 bits wide: 1.5 byte per entry, rounded up to whole sectors
#define FAT_BLOCK_COUNT (((DISK_BLOCK_COUNT) * 3 / 2 + 1 + DISK_BLOCK_SIZE - 1) / DISK_BLOCK_SIZE)
#define FAT_SIZE_BYTES (FAT_BLOCK_COUNT * DISK_BLOCK_SIZE)
#define FAT_ENTRIES_COUNT_TOTAL ((FAT_SIZE_BYTES * 2) / 3)
// Highest valid internal cluster index (= FAT cluster number of the last data cluster)
#define CLUSTER_INDEX_MAX (DISK_BLOCK_COUNT - FAT_BLOCK_COUNT - 1)

#define DIRECTORY_ENTRY_SIZE 32
#define DIRECTORY_ENTRIES_COUNT (DISK_BLOCK_SIZE / DIRECTORY_ENTRY_SIZE)

#if CLUSTER_INDEX_MAX >= FAT_ENTRIES_COUNT_TOTAL
#error "FAT is too small for the disk size"
#endif
#if CLUSTER_INDEX_MAX >= 4085
#error "Too many clusters for FAT12"
#endif

class MassStorageManager
{
public:
    static void Setup();
    static void Loop();
    static void PrintDirectoryListing();
    static int32_t WriteHook(uint32_t lba, uint32_t offset, uint8_t* buffer, uint32_t bufsize);
    static int32_t ReadHook(uint32_t lba, uint32_t offset, void* buffer, uint32_t bufsize);
    static uint16_t CreateFile(const char *fileName, const char *fileExtension, const char *fileContent, int fileContentSize, bool hidden = false, bool isFolder = false, uint16_t currentFolder = 1, uint16_t parentFolderCluster = 1);
    static uint16_t GetNextFreeClusterIndex();
    static bool ejected;
    static uint32_t tud_msc_test_unit_ready_cb_count;
    static void EjectInject();
private:
    enum class ClusterType
    {
        Unknown,
        System,
        Directory,
        DataSingle,
        DataFirst,
        DataIntermediate,
        DataLast
    };
    static absolute_time_t timeToWaitBeforeInjection;
    static absolute_time_t timeToWaitBeforeEjection;
    static uint16_t BricoROMBankClusterNumber[FLASH_MAX_ROM_BANKS];
    
    static uint8_t MBR[62];
    static uint16_t VFAT[FAT_ENTRIES_COUNT_TOTAL];
    static uint8_t FATImage[FAT_SIZE_BYTES];
    static uint8_t OverflowCluster[DISK_BLOCK_SIZE];
    static uint8_t ClustersContent[DISK_BLOCK_COUNT_RAM][DISK_BLOCK_SIZE];
    
    static void InitStorageContent();
    static void ReadMBR(void* buffer);
    static void EncodeFATImage();
    static void DecodeFATImage();
    static void ReadFAT(int fatSectorIndex, void* buffer);
    static void WriteFAT(int fatSectorIndex, void* buffer);
    static void WriteCluster(int clusterIndex, void* buffer);
    static uint8_t *GetClusterMemoryLocation(int clusterIndex);
    static int GetFreeRAMClustersAvailable();
    static void FileCopyComplete(int parentDirectoryCluster, int parentDirectoryEntryIndex);
    static ClusterType GetClusterInfo(int clusterIndex, int &parentDirectoryCluster, int &parentDirectoryEntryIndex, int &firstDataCluster);
    static bool FindClusterDirectoryEntry(int clusterIndex, int &parentDirectoryCluster, int &parentDirectoryEntryIndex);
    static uint8_t * FindDirectoryClusterData(int directoryClusterIndex);
    static void PrintDirectoryListing(int dirCluster, int depth);
    static void BuildLongFileName(const uint8_t *pClusterData, uint8_t *szFileNameBuffer);
    static void FormatFileName(const uint8_t *pDirEntry, uint8_t *pTargetBuffer13Bytes);
    static void FormatDepthIndentation(int depth);
#ifdef MASS_STORAGE_DEBUG
    static void DebugCluster(int clusterNumber);
    static void DebugPrettyPrintDirectoryBuffer(uint8_t *buffer);
#endif
    static int CountPreviousClusters(int clusterIndex);
    static bool IsValidFileExtension(const char *extension);
};