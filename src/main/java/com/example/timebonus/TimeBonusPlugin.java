package com.example.timebonus;

import net.milkbowl.vault.economy.Economy;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.RegisteredServiceProvider;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitRunnable;

import java.util.HashMap;
import java.util.UUID;

public final class TimeBonusPlugin extends JavaPlugin {

    private Economy economy;
    private final HashMap<UUID, Integer> minutesPlayed = new HashMap<>();
    private final HashMap<UUID, Integer> dailyClaims = new HashMap<>();

    @Override
    public void onEnable() {
        saveDefaultConfig();

        if (!setupEconomy()) {
            getLogger().severe("Не найден плагин Vault или экономический плагин (например, EssentialsX)! Плагин отключается.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }

        startPlaytimeTracker();

        getLogger().info("TimeBonus Plugin успешно запущен!");
    }

    @Override
    public void onDisable() {
        minutesPlayed.clear();
        dailyClaims.clear();
        getLogger().info("TimeBonus Plugin отключен.");
    }

    private boolean setupEconomy() {
        if (getServer().getPluginManager().getPlugin("Vault") == null) {
            return false;
        }
        RegisteredServiceProvider<Economy> rsp = getServer().getServicesManager().getRegistration(Economy.class);
        if (rsp == null) {
            return false;
        }
        economy = rsp.getProvider();
        return economy != null;
    }

    private void startPlaytimeTracker() {
        // Запускаем задачу каждую минуту (1200 тиков = 60 секунд * 20 тиков)
        new BukkitRunnable() {
            @Override
            public void run() {
                int requiredMinutes = getConfig().getInt("required-minutes", 30);
                int dailyLimit = getConfig().getInt("daily-limit", 6);

                for (Player player : Bukkit.getOnlinePlayers()) {
                    UUID uuid = player.getUniqueId();

                    // Проверяем лимит наград на сегодня
                    int currentClaims = dailyClaims.getOrDefault(uuid, 0);
                    if (currentClaims >= dailyLimit) {
                        continue;
                    }

                    // Увеличиваем время игры на 1 минуту
                    int currentMinutes = minutesPlayed.getOrDefault(uuid, 0) + 1;

                    if (currentMinutes >= requiredMinutes) {
                        // Игрок отыграл нужное время, выдаем награду
                        giveReward(player, currentClaims + 1, dailyLimit, requiredMinutes);
                        
                        // Сбрасываем счетчик минут для следующей награды
                        minutesPlayed.put(uuid, 0);
                        
                        // Увеличиваем счетчик полученных наград
                        dailyClaims.put(uuid, currentClaims + 1);
                    } else {
                        // Обновляем количество отыгранных минут
                        minutesPlayed.put(uuid, currentMinutes);
                    }
                }
            }
        }.runTaskTimer(this, 1200L, 1200L);
    }

    private void giveReward(Player player, int currentClaimNumber, int dailyLimit, int requiredMinutes) {
        double rewardAmount = getRewardForPlayer(player);
        
        // Начисляем деньги через Vault
        economy.depositPlayer(player, rewardAmount);

        // Формируем и отправляем сообщение
        String msgTemplate = getConfig().getString("messages.reward-received", "<green>Бонус выдан!");
        String formattedMsg = msgTemplate
                .replace("%amount%", String.valueOf(rewardAmount))
                .replace("%minutes%", String.valueOf(requiredMinutes))
                .replace("%current%", String.valueOf(currentClaimNumber))
                .replace("%limit%", String.valueOf(dailyLimit));

        player.sendMessage(MiniMessage.miniMessage().deserialize(formattedMsg));
    }

    private double getRewardForPlayer(Player player) {
        // Полный список групп от самой престижной к базовой
        String[] groups = {
                "vsemag", "vlastelin", "vladelec", "osnovatel", "sozdatel",
                "operator", "gladmin", "admin", "moderator", "creative",
                "deluxe", "premium", "lux", "vip", "default"
        };

        for (String group : groups) {
            String path = "rewards." + group;
            if (getConfig().contains(path)) {
                String permission = getConfig().getString(path + ".permission");
                if (permission != null && player.hasPermission(permission)) {
                    return getConfig().getDouble(path + ".amount", 100.0);
                }
            }
        }

        // Страховочный возврат, если что-то пошло не так
        return 100.0;
    }
}
