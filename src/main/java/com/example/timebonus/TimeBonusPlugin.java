package com.example.timebonus;

import net.luckperms.api.LuckPerms;
import net.luckperms.api.model.user.User;
import net.milkbowl.vault.economy.Economy;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.command.TabCompleter;
import org.bukkit.entity.Player;
import org.bukkit.plugin.RegisteredServiceProvider;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitRunnable;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.UUID;

public final class TimeBonusPlugin extends JavaPlugin implements CommandExecutor, TabCompleter {

    private Economy economy;
    private LuckPerms luckPerms;
    private final HashMap<UUID, Integer> minutesPlayed = new HashMap<>();
    private final HashMap<UUID, Integer> dailyClaims = new HashMap<>();

    @Override
    public void onEnable() {
        saveDefaultConfig();

        if (!setupEconomy()) {
            getLogger().severe("Не найден плагин Vault или экономический плагин! Плагин отключается.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }

        setupLuckPerms();

        if (getCommand("timebonus") != null) {
            getCommand("timebonus").setExecutor(this);
            getCommand("timebonus").setTabCompleter(this);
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

    private void setupLuckPerms() {
        RegisteredServiceProvider<LuckPerms> provider = Bukkit.getServicesManager().getRegistration(LuckPerms.class);
        if (provider != null) {
            luckPerms = provider.getProvider();
        } else {
            getLogger().warning("LuckPerms не найден! Определение групп будет работать в резервном режиме.");
        }
    }

    private void startPlaytimeTracker() {
        new BukkitRunnable() {
            @Override
            public void run() {
                int requiredMinutes = getConfig().getInt("required-minutes", 30);
                int dailyLimit = getConfig().getInt("daily-limit", 6);

                for (Player player : Bukkit.getOnlinePlayers()) {
                    UUID uuid = player.getUniqueId();

                    int currentClaims = dailyClaims.getOrDefault(uuid, 0);
                    if (currentClaims >= dailyLimit) {
                        continue;
                    }

                    int currentMinutes = minutesPlayed.getOrDefault(uuid, 0) + 1;

                    if (currentMinutes >= requiredMinutes) {
                        giveReward(player, currentClaims + 1, dailyLimit, requiredMinutes);
                        minutesPlayed.put(uuid, 0);
                        dailyClaims.put(uuid, currentClaims + 1);
                    } else {
                        minutesPlayed.put(uuid, currentMinutes);
                    }
                }
            }
        }.runTaskTimer(this, 1200L, 1200L);
    }

    private void giveReward(Player player, int currentClaimNumber, int dailyLimit, int requiredMinutes) {
        double rewardAmount = getRewardForPlayer(player);
        economy.depositPlayer(player, rewardAmount);

        String msgTemplate = getConfig().getString("messages.reward-received", "<green>Бонус выдан!");
        String formattedMsg = msgTemplate
                .replace("%amount%", String.valueOf(rewardAmount))
                .replace("%minutes%", String.valueOf(requiredMinutes))
                .replace("%current%", String.valueOf(currentClaimNumber))
                .replace("%limit%", String.valueOf(dailyLimit));

        player.sendMessage(MiniMessage.miniMessage().deserialize(formattedMsg));
    }

    private double getRewardForPlayer(Player player) {
        String primaryGroup = null;

        // Если LuckPerms установлен, получаем первичную группу игрока напрямую
        if (luckPerms != null) {
            User user = luckPerms.getUserManager().getUser(player.getUniqueId());
            if (user != null) {
                primaryGroup = user.getPrimaryGroup().toLowerCase();
            }
        }

        // 1. Проверяем по названию основной группы из LuckPerms
        if (primaryGroup != null && getConfig().contains("rewards." + primaryGroup)) {
            return getConfig().getDouble("rewards." + primaryGroup + ".amount", 100.0);
        }

        // 2. Резервная проверка (если LuckPerms не подключен или у игрока есть специальное право)
        String[] groups = {
                "vsemag", "vlastelin", "vladelec", "osnovatel", "sozdatel",
                "operator", "gladmin", "admin", "moderator", "creative",
                "deluxe", "premium", "lux", "vip"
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

        // Если группа не найдена, выдаем награду по умолчанию
        return getConfig().getDouble("rewards.default.amount", 100.0);
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("timebonus.admin")) {
            String noPerm = getConfig().getString("messages.permission-message", "<red>У вас нет прав!");
            sender.sendMessage(MiniMessage.miniMessage().deserialize(noPerm));
            return true;
        }

        if (args.length == 0) {
            sendHelp(sender);
            return true;
        }

        String subCommand = args[0].toLowerCase();

        switch (subCommand) {
            case "reload":
                reloadConfig();
                String reloadMsg = getConfig().getString("messages.reload-success", "<green>Конфиг перезагружен!");
                sender.sendMessage(MiniMessage.miniMessage().deserialize(reloadMsg));
                break;

            case "reset":
                if (args.length < 2) {
                    sender.sendMessage(MiniMessage.miniMessage().deserialize("<red>Использование: /tb reset <игрок>"));
                    return true;
                }
                Player targetReset = Bukkit.getPlayer(args[1]);
                if (targetReset == null) {
                    String notFound = getConfig().getString("messages.player-not-found", "<red>Игрок не найден!");
                    sender.sendMessage(MiniMessage.miniMessage().deserialize(notFound));
                    return true;
                }
                minutesPlayed.remove(targetReset.getUniqueId());
                dailyClaims.remove(targetReset.getUniqueId());

                String resetMsg = getConfig().getString("messages.reset-success", "<green>Сброшено!")
                        .replace("%player%", targetReset.getName());
                sender.sendMessage(MiniMessage.miniMessage().deserialize(resetMsg));
                break;

            case "give":
                if (args.length < 2) {
                    sender.sendMessage(MiniMessage.miniMessage().deserialize("<red>Использование: /tb give <игрок>"));
                    return true;
                }
                Player targetGive = Bukkit.getPlayer(args[1]);
                if (targetGive == null) {
                    String notFound = getConfig().getString("messages.player-not-found", "<red>Игрок не найден!");
                    sender.sendMessage(MiniMessage.miniMessage().deserialize(notFound));
                    return true;
                }
                int currentClaims = dailyClaims.getOrDefault(targetGive.getUniqueId(), 0);
                int dailyLimit = getConfig().getInt("daily-limit", 6);
                int requiredMinutes = getConfig().getInt("required-minutes", 30);

                giveReward(targetGive, currentClaims + 1, dailyLimit, requiredMinutes);
                dailyClaims.put(targetGive.getUniqueId(), currentClaims + 1);

                String giveMsg = getConfig().getString("messages.give-success", "<green>Выдано!")
                        .replace("%player%", targetGive.getName());
                sender.sendMessage(MiniMessage.miniMessage().deserialize(giveMsg));
                break;

            case "stats":
                if (args.length < 2) {
                    sender.sendMessage(MiniMessage.miniMessage().deserialize("<red>Использование: /tb stats <игрок>"));
                    return true;
                }
                Player targetStats = Bukkit.getPlayer(args[1]);
                if (targetStats == null) {
                    String notFound = getConfig().getString("messages.player-not-found", "<red>Игрок не найден!");
                    sender.sendMessage(MiniMessage.miniMessage().deserialize(notFound));
                    return true;
                }
                int minutes = minutesPlayed.getOrDefault(targetStats.getUniqueId(), 0);
                int claims = dailyClaims.getOrDefault(targetStats.getUniqueId(), 0);
                int reqMin = getConfig().getInt("required-minutes", 30);
                int limit = getConfig().getInt("daily-limit", 6);

                List<String> statsLines = getConfig().getStringList("messages.stats");
                for (String line : statsLines) {
                    String formatted = line
                            .replace("%player%", targetStats.getName())
                            .replace("%minutes%", String.valueOf(minutes))
                            .replace("%required%", String.valueOf(reqMin))
                            .replace("%claims%", String.valueOf(claims))
                            .replace("%limit%", String.valueOf(limit));
                    sender.sendMessage(MiniMessage.miniMessage().deserialize(formatted));
                }
                break;

            default:
                sendHelp(sender);
                break;
        }

        return true;
    }

    private void sendHelp(CommandSender sender) {
        List<String> helpLines = getConfig().getStringList("messages.help");
        for (String line : helpLines) {
            sender.sendMessage(MiniMessage.miniMessage().deserialize(line));
        }
    }

    @Override
    public List<String> onTabComplete(CommandSender sender, Command command, String alias, String[] args) {
        List<String> completions = new ArrayList<>();

        if (!sender.hasPermission("timebonus.admin")) {
            return completions;
        }

        if (args.length == 1) {
            completions.add("reload");
            completions.add("reset");
            completions.add("give");
            completions.add("stats");
        } else if (args.length == 2 && (args[0].equalsIgnoreCase("reset") || args[0].equalsIgnoreCase("give") || args[0].equalsIgnoreCase("stats"))) {
            for (Player player : Bukkit.getOnlinePlayers()) {
                completions.add(player.getName());
            }
        }

        return completions;
    }
}
